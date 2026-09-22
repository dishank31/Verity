"""AI result cache with single-flight deduplication.

Responsibilities:
- Persist AI outputs keyed by a deterministic hash so identical work is never
  paid for twice (page refreshes, double-clicks, StrictMode remounts, and the
  same question asked by many businesses in the same industry).
- Coalesce concurrent identical requests ("single-flight"): N callers asking
  for the same key at the same moment produce exactly one provider call.
- Serve stale entries when every provider fails (stale-if-error), so a quota
  exhaustion degrades gracefully instead of breaking the UI.

The cache NEVER owns truth: it stores derived artifacts (narratives,
parses, outlines). Business data stays in the relational tables.
"""
import hashlib
import json
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional

from sqlmodel import Session, select

try:
    from config import settings
    from db import engine
    from models.ai_cache import AICacheEntry
    from utils.logger import get_logger
except ImportError:
    from .config import settings
    from .db import engine
    from .models.ai_cache import AICacheEntry
    from .utils.logger import get_logger

logger = get_logger(__name__)

# Tests may swap this for an isolated engine.
_engine = engine


def set_engine(eng) -> None:
    global _engine
    _engine = eng


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def make_key(namespace: str, *parts: Any) -> str:
    """Deterministic cache key: namespace + stable JSON of the parts."""
    try:
        blob = json.dumps(parts, sort_keys=True, default=str)
    except (TypeError, ValueError):
        blob = str(parts)
    digest = hashlib.sha256(f"{namespace}|{blob}".encode("utf-8")).hexdigest()
    return f"{namespace}:{digest}"


def day_bucket(ttl_hours: int) -> str:
    """Bucket key that changes every `ttl_hours`, so cached artifacts refresh
    on a predictable cadence even without expiry logic."""
    epoch = int(_now().timestamp())
    return str(epoch // (ttl_hours * 3600))


# ---------------------------------------------------------------------------
# Raw cache ops (all failures are non-fatal: cache must never break requests)
# ---------------------------------------------------------------------------

def cache_get(session: Optional[Session], cache_key: str, allow_stale: bool = False) -> Optional[Dict]:
    try:
        owns = session is None
        if owns:
            session = Session(_engine)
        try:
            row = session.exec(
                select(AICacheEntry).where(AICacheEntry.cache_key == cache_key)
            ).first()
            if row is None:
                return None
            fresh = row.expires_at is None or _as_aware(row.expires_at) >= _now()
            if not fresh and not allow_stale:
                return None
            payload = dict(row.payload or {})
            payload.setdefault("_cached", True)
            if not fresh:
                payload["_stale"] = True
            return payload
        finally:
            if owns:
                session.close()
    except Exception as e:
        logger.warning(f"AI cache get failed (non-fatal): {e}")
        return None


def cache_put(session: Optional[Session], cache_key: str, namespace: str,
              payload: Dict, ttl_seconds: Optional[int],
              business_id: Optional[int] = None) -> bool:
    if payload is None or "error" in payload:
        return False
    try:
        owns = session is None
        if owns:
            session = Session(_engine)
        try:
            expires_at = (
                _now() + timedelta(seconds=ttl_seconds) if ttl_seconds else None
            )
            row = session.exec(
                select(AICacheEntry).where(AICacheEntry.cache_key == cache_key)
            ).first()
            clean = {k: v for k, v in payload.items() if k not in ("_cached", "_stale")}
            if row is None:
                row = AICacheEntry(cache_key=cache_key, namespace=namespace,
                                   business_id=business_id, payload=clean,
                                   created_at=_now().replace(tzinfo=None),
                                   expires_at=expires_at.replace(tzinfo=None) if expires_at else None)
            else:
                row.payload = clean
                row.expires_at = expires_at.replace(tzinfo=None) if expires_at else None
            session.add(row)
            session.commit()
            return True
        finally:
            if owns:
                session.close()
    except Exception as e:
        try:
            session.rollback()
        except Exception:
            pass
        logger.warning(f"AI cache put failed (non-fatal): {e}")
        return False


# ---------------------------------------------------------------------------
# Single-flight: collapse concurrent identical calls into one producer run.
# ---------------------------------------------------------------------------

_inflight_lock = threading.Lock()
_inflight: Dict[str, threading.Event] = {}


def single_flight(cache_key: str, producer: Callable[[], Dict],
                  wait_timeout: float = 90.0) -> Dict:
    """Run `producer` at most once per key among concurrent callers.

    Waiters block briefly; if the leader succeeds they read the cached value.
    If the leader failed (nothing cached), one waiter retries the work itself
    rather than returning nothing.
    """
    with _inflight_lock:
        event = _inflight.get(cache_key)
        is_leader = event is None
        if is_leader:
            event = threading.Event()
            _inflight[cache_key] = event

    if is_leader:
        try:
            return producer()
        finally:
            with _inflight_lock:
                _inflight.pop(cache_key, None)
            event.set()

    event.wait(timeout=wait_timeout)
    cached = cache_get(None, cache_key, allow_stale=False)
    if cached is not None:
        return cached
    # Leader failed before caching anything — do the work ourselves once.
    return producer()
