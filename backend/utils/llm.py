import json
import re
import time
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Type, TypeVar

import google.generativeai as genai
from pydantic import BaseModel

try:
    from config import settings
    from services import ai_cache
    from .logger import get_logger
    from .llm_validation import (
        LLMValidationError,
        compute_backoff_delay,
        extract_json_dict,
        is_permanent_error,
        parse_and_validate_llm_output,
    )
except ImportError:
    from ..config import settings
    from ..services import ai_cache
    from .logger import get_logger
    from .llm_validation import (
        LLMValidationError,
        compute_backoff_delay,
        extract_json_dict,
        is_permanent_error,
        parse_and_validate_llm_output,
    )

T = TypeVar("T", bound=BaseModel)

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Multi-provider LLM router with reliability controls.
#
# Design rules:
#   1. Cache first. If an identical result is already stored, no provider is
#      touched at all.
#   2. Never fire a request at a provider we know is exhausted. Rate-limit
#      responses carry a retry delay; we honour it as a cooldown, and soft
#      daily ceilings stop us from burning calls once a quota is spent.
#   3. One slow provider cannot stall the product — every call is bounded by
#      AI_CALL_TIMEOUT_SECONDS and providers are tried in priority order,
#      with bounded retries + exponential backoff with jitter for transient
#      failures and validation errors.
#   4. When everything fails we surface {"error": ...} so callers can fall
#      back to deterministic/template output. The UI never shows raw errors.
# ---------------------------------------------------------------------------

api_key = settings.GEMINI_API_KEY

if api_key:
    try:
        genai.configure(api_key=api_key)
        logger.info("Configured Google GenerativeAI (Gemini)")
    except Exception as e:
        logger.error(f"Failed to initialize Gemini client: {e}")
else:
    logger.warning("No GEMINI_API_KEY provided.")

# --- Lazy client factories ---
_groq_client = None
_openrouter_client = None
_ollama_client = None


def _get_groq():
    global _groq_client
    if _groq_client is None:
        if not settings.GROQ_API_KEY:
            return None
        try:
            from groq import Groq
            _groq_client = Groq(
                api_key=settings.GROQ_API_KEY,
                timeout=settings.AI_CALL_TIMEOUT_SECONDS,
            )
        except Exception as e:
            logger.warning(f"Groq client unavailable: {e}")
            return None
    return _groq_client


def _get_openai_client(base_url: str, key: str):
    from openai import OpenAI
    return OpenAI(
        base_url=base_url,
        api_key=key,
        timeout=settings.AI_CALL_TIMEOUT_SECONDS,
    )


def _get_openrouter():
    global _openrouter_client
    if _openrouter_client is None:
        if not settings.OPENROUTER_API_KEY:
            return None
        try:
            _openrouter_client = _get_openai_client(
                "https://openrouter.ai/api/v1", settings.OPENROUTER_API_KEY
            )
        except Exception as e:
            logger.warning(f"OpenRouter client unavailable: {e}")
            return None
    return _openrouter_client


def _get_ollama():
    global _ollama_client
    if _ollama_client is None:
        if not settings.OLLAMA_ENABLED:
            return None
        try:
            _ollama_client = _get_openai_client(settings.OLLAMA_BASE_URL, "ollama")
        except Exception as e:
            logger.warning(f"Ollama client unavailable: {e}")
            return None
    return _ollama_client


# ---------------------------------------------------------------------------
# Reliability state (per process; safe to be per-worker in production)
# ---------------------------------------------------------------------------

_RETRY_DELAY_RE = re.compile(r"retry in\s*([0-9]+(?:\.[0-9]+)?)\s*s", re.IGNORECASE)

_provider_cooldown_until: Dict[str, float] = {}     # name -> epoch seconds
_daily_counts: Dict[str, Dict[str, Any]] = {}       # name -> {"date": date, "count": int}
_stats: Dict[str, int] = {}


def _stat(name: str) -> None:
    _stats[name] = _stats.get(name, 0) + 1


def get_ai_usage_snapshot() -> Dict[str, Any]:
    """Operational view of the AI layer for monitoring."""
    now = time.time()
    cooling = {p: round(until - now, 1) for p, until in _provider_cooldown_until.items() if until > now}
    counts = {p: v["count"] for p, v in _daily_counts.items()}
    return {
        "mode": settings.AI_MODE,
        "stats": dict(_stats),
        "daily_counts": counts,
        "cooling_down_seconds": cooling,
    }


def _is_rate_limit(err: Exception) -> bool:
    s = str(err).lower()
    return "429" in s or "rate limit" in s or "rate_limit" in s or "quota" in s or "resource_exhausted" in s


def _cooldown_from_error(fn_name: str, err: Exception) -> float:
    """Honour the provider's own retry hint when present, else default 60s."""
    m = _RETRY_DELAY_RE.search(str(err))
    seconds = float(m.group(1)) + 2.0 if m else 60.0
    seconds = min(seconds, 3600.0)
    _provider_cooldown_until[fn_name] = time.time() + seconds
    logger.warning(f"{fn_name} cooling down for {seconds:.0f}s")
    return seconds


def _provider_available(fn_name: str) -> bool:
    if time.time() < _provider_cooldown_until.get(fn_name, 0):
        return False
    limit = {
        "_call_gemini_text": settings.AI_DAILY_LIMIT_GEMINI,
        "_call_groq": settings.AI_DAILY_LIMIT_GROQ,
        "_call_openrouter": settings.AI_DAILY_LIMIT_OPENROUTER,
        "_call_ollama": 10_000_000,
    }.get(fn_name)
    entry = _daily_counts.get(fn_name)
    today = datetime.now(timezone.utc).date()
    if entry is None or entry["date"] != today:
        _daily_counts[fn_name] = {"date": today, "count": 0}
        entry = _daily_counts[fn_name]
    return not (limit is not None and entry["count"] >= limit)


def _record_success(fn_name: str) -> None:
    entry = _daily_counts.setdefault(
        fn_name, {"date": datetime.now(timezone.utc).date(), "count": 0}
    )
    if entry["date"] != datetime.now(timezone.utc).date():
        entry["date"] = datetime.now(timezone.utc).date()
        entry["count"] = 0
    entry["count"] += 1


# ---------------------------------------------------------------------------
# Response handling
# ---------------------------------------------------------------------------

def _extract_json(text: str) -> Dict[str, Any]:
    """Parse JSON from an LLM reply, tolerating markdown fences / extra prose."""
    return extract_json_dict(text)


def _full_prompt(prompt: str, context: str) -> str:
    return f"{prompt}\n\nINPUT_DATA:\n{context}"


# --- Provider call wrappers (each returns raw text) ---

def _call_groq(prompt: str, context: str) -> str:
    client = _get_groq()
    if client is None:
        raise RuntimeError("Groq not configured")
    resp = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"INPUT_DATA:\n{context}"},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )
    return resp.choices[0].message.content


def _call_openrouter(prompt: str, context: str) -> str:
    client = _get_openrouter()
    if client is None:
        raise RuntimeError("OpenRouter not configured")
    resp = client.chat.completions.create(
        model=settings.OPENROUTER_MODEL,
        messages=[{"role": "user", "content": _full_prompt(prompt, context)}],
        temperature=0.2,
    )
    return resp.choices[0].message.content


def _call_ollama(prompt: str, context: str) -> str:
    client = _get_ollama()
    if client is None:
        raise RuntimeError("Ollama not configured")
    resp = client.chat.completions.create(
        model=settings.OLLAMA_MODEL,
        messages=[{"role": "user", "content": _full_prompt(prompt, context)}],
        temperature=0.2,
    )
    return resp.choices[0].message.content


def _call_gemini_text(prompt: str, context: str) -> str:
    if not api_key:
        raise RuntimeError("Gemini not configured")
    model = genai.GenerativeModel(settings.LLM_MODEL, system_instruction=prompt)
    try:
        resp = model.generate_content(
            f"INPUT_DATA:\n{context}",
            generation_config=genai.GenerationConfig(
                temperature=0.2, response_mime_type="application/json"
            ),
            request_options={"timeout": settings.AI_CALL_TIMEOUT_SECONDS},
        )
    except TypeError:
        resp = model.generate_content(
            f"INPUT_DATA:\n{context}",
            generation_config=genai.GenerationConfig(
                temperature=0.2, response_mime_type="application/json"
            ),
        )
    return resp.text


_CHAINS = {
    "parsing": [_call_groq, _call_openrouter, _call_gemini_text],
    "heavy_text": [_call_openrouter, _call_groq, _call_gemini_text],
    "simple": [_call_ollama, _call_groq, _call_openrouter, _call_gemini_text],
    "default": [_call_groq, _call_openrouter, _call_gemini_text],
}


def _run_chain(task_type: str, prompt: str, context: str) -> Dict[str, Any]:
    """Try each available provider in order, with bounded retry for transient failures."""
    chain = _CHAINS.get(task_type, _CHAINS["default"])
    last_error: Optional[Exception] = None
    max_attempts = max(1, int(getattr(settings, "LLM_MAX_RETRIES", 3)))
    base_delay = float(getattr(settings, "LLM_RETRY_BASE_DELAY", 0.5))
    max_delay = float(getattr(settings, "LLM_RETRY_MAX_DELAY", 8.0))

    for fn in chain:
        if not _provider_available(fn.__name__):
            logger.info(f"Skipping {fn.__name__} (cooldown or daily ceiling)")
            continue

        for attempt in range(max_attempts):
            try:
                started = time.time()
                raw_text = fn(prompt, context)
                parsed = _extract_json(raw_text)
                _record_success(fn.__name__)
                _stat(f"{fn.__name__}|ok")
                logger.info(
                    f"LLM[{task_type}] via {fn.__name__} ok in {time.time() - started:.1f}s "
                    f"(attempt {attempt + 1}/{max_attempts})"
                )
                return parsed
            except Exception as e:
                last_error = e
                _stat(f"{fn.__name__}|error")
                if _is_rate_limit(e):
                    _cooldown_from_error(fn.__name__, e)
                    break  # Move to next provider immediately instead of blocking on cooldown
                if is_permanent_error(e):
                    logger.warning(f"{fn.__name__} permanent failure ({type(e).__name__}); skipping retries")
                    break
                if attempt + 1 < max_attempts:
                    delay = compute_backoff_delay(attempt, base_delay, max_delay, e)
                    logger.warning(
                        f"{fn.__name__} transient error on attempt {attempt + 1}/{max_attempts} "
                        f"({type(e).__name__}); retrying in {delay:.2f}s"
                    )
                    time.sleep(delay)
                else:
                    logger.warning(f"{fn.__name__} failed after {max_attempts} attempts; trying next provider")

    raise last_error or RuntimeError("no LLM provider available")


def generate_content(
    prompt: str,
    context: str,
    model: str = None,
    task_type: str = "default",
    cache_ttl: Optional[int] = None,
    cache_ns: Optional[str] = None,
    business_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Route a text/JSON generation request through cache -> providers.

    cache_ttl: when set, results are cached for this many seconds and
    identical requests are served without touching any provider.
    """
    mode = settings.AI_MODE

    key = None
    if cache_ttl:
        key = ai_cache.make_key(cache_ns or f"gen:{task_type}", prompt, context)

    # 1. Cache lookup (also honoured in cache_only mode).
    if key:
        cached = ai_cache.cache_get(None, key, allow_stale=False)
        if cached is not None:
            _stat("cache_hit")
            return cached

    if mode == "off":
        return {"error": "ai_disabled"}
    if mode == "cache_only":
        stale = ai_cache.cache_get(None, key, allow_stale=True) if key else None
        return stale or {"error": "ai_cache_only_mode"}

    # 2. Single-flight + providers.
    def produce() -> Dict[str, Any]:
        try:
            result = _run_chain(task_type, prompt, context)
            if key:
                ai_cache.cache_put(
                    None, key, cache_ns or f"gen:{task_type}",
                    result, cache_ttl, business_id,
                )
            return result
        except Exception as e:
            logger.error(f"All LLM providers failed for task_type={task_type}: {type(e).__name__}")
            if key:
                stale = ai_cache.cache_get(None, key, allow_stale=True)
                if stale is not None:
                    _stat("stale_served")
                    return stale
            return {"error": str(e)}

    if key:
        return ai_cache.single_flight(key, produce)
    return produce()


def generate_validated_content(
    prompt: str,
    context: str,
    response_model: Type[T],
    *,
    model: str = None,
    task_type: str = "default",
    cache_ttl: Optional[int] = None,
    cache_ns: Optional[str] = None,
    business_id: Optional[int] = None,
    max_retries: Optional[int] = None,
    generator_fn=None,
) -> Dict[str, Any]:
    """Call LLM with bounded retries and validate the result against a Pydantic v2 model.

    Always returns a dict: either the validated model dump (with ai_status='ai')
    or a structured error dict (with 'error' and optional 'validation_errors').
    """
    gen_fn = generator_fn or generate_content
    attempts = max(1, int(max_retries if max_retries is not None else getattr(settings, "LLM_MAX_RETRIES", 3)))
    base_delay = float(getattr(settings, "LLM_RETRY_BASE_DELAY", 0.5))
    max_delay = float(getattr(settings, "LLM_RETRY_MAX_DELAY", 8.0))
    last_validation_err: Optional[LLMValidationError] = None

    for attempt in range(attempts):
        # Only consult cache on the first attempt; retries force fresh generation if cached value failed schema.
        effective_ttl = cache_ttl if attempt == 0 else None
        raw = gen_fn(
            prompt,
            context,
            model=model,
            task_type=task_type,
            cache_ttl=effective_ttl,
            cache_ns=cache_ns,
            business_id=business_id,
        )

        if not isinstance(raw, dict):
            last_validation_err = LLMValidationError("Non-dict response from LLM router.")
        elif "error" in raw:
            err_str = str(raw["error"])
            if err_str in ("ai_disabled", "ai_cache_only_mode"):
                return {"error": err_str, "ai_status": "unavailable"}
            # generate_content already ran bounded retries across providers for transport/rate errors
            return {"error": err_str, "ai_status": "unavailable"}
        else:
            was_cached = bool(raw.get("_cached"))
            was_stale = bool(raw.get("_stale"))
            try:
                validated = parse_and_validate_llm_output(raw, response_model)
                data = validated.model_dump(mode="json")
                data["ai_status"] = "ai"
                if was_cached:
                    data["_cached"] = True
                if was_stale:
                    data["_stale"] = True
                return data
            except LLMValidationError as exc:
                last_validation_err = exc
                _stat("validation|error")
                logger.warning(
                    f"LLM output failed {response_model.__name__} validation on attempt "
                    f"{attempt + 1}/{attempts}: {exc.message}"
                )

        if attempt + 1 < attempts:
            delay = compute_backoff_delay(attempt, base_delay, max_delay)
            time.sleep(delay)

    return {
        "error": last_validation_err.message if last_validation_err else "Validation failed",
        "validation_errors": last_validation_err.errors if last_validation_err else [],
        "ai_status": "failed",
    }


def generate_content_with_image(
    prompt: str,
    image_bytes: bytes,
    mime_type: str,
    model: str = None,
    cache_ttl: Optional[int] = None,
    response_model: Optional[Type[T]] = None,
) -> Dict[str, Any]:
    """Vision path (Gemini-only), with bounded retry, optional Pydantic validation, and cache/cooldown discipline."""
    import hashlib

    mode = settings.AI_MODE
    key = ai_cache.make_key("vision", prompt, hashlib.md5(image_bytes).hexdigest()) if cache_ttl else None

    if key:
        cached = ai_cache.cache_get(None, key, allow_stale=False)
        if cached is not None:
            _stat("cache_hit")
            if response_model is not None:
                try:
                    return parse_and_validate_llm_output(cached, response_model).model_dump(mode="json")
                except LLMValidationError:
                    pass
            else:
                return cached
    if mode == "off":
        return {"error": "ai_disabled"}
    if mode == "cache_only":
        stale = ai_cache.cache_get(None, key, allow_stale=True) if key else None
        return stale or {"error": "ai_cache_only_mode"}

    if not api_key:
        return {"error": "LLM client not initialized"}

    target_model = model or settings.LLM_MODEL
    models_to_try = [target_model, "gemini-2.0-flash", "gemini-flash-latest"]
    seen = []
    for m in models_to_try:
        if m not in seen:
            seen.append(m)

    max_attempts = max(1, int(getattr(settings, "LLM_MAX_RETRIES", 3)))
    base_delay = float(getattr(settings, "LLM_RETRY_BASE_DELAY", 0.5))
    max_delay = float(getattr(settings, "LLM_RETRY_MAX_DELAY", 8.0))
    last_error = None

    for current_model in seen:
        fname = f"_vision_{current_model}"
        if not _provider_available(fname):
            continue
        for attempt in range(max_attempts):
            try:
                started = time.time()
                gemini_model = genai.GenerativeModel(current_model, system_instruction=prompt)
                image_part = {"mime_type": mime_type, "data": image_bytes}
                try:
                    response = gemini_model.generate_content(
                        [image_part, "Extract the data according to the system instructions."],
                        generation_config=genai.GenerationConfig(
                            temperature=0.2, response_mime_type="application/json"),
                        request_options={"timeout": settings.AI_CALL_TIMEOUT_SECONDS},
                    )
                except TypeError:
                    response = gemini_model.generate_content(
                        [image_part, "Extract the data according to the system instructions."],
                        generation_config=genai.GenerationConfig(
                            temperature=0.2, response_mime_type="application/json"),
                    )

                parsed = _extract_json(response.text)
                if response_model is not None:
                    parsed = parse_and_validate_llm_output(parsed, response_model).model_dump(mode="json")

                _record_success(fname)
                _stat(f"{fname}|ok")
                logger.info(f"Gemini vision {current_model} ok in {time.time() - started:.1f}s")

                if key:
                    ai_cache.cache_put(None, key, "vision", parsed, cache_ttl)
                return parsed
            except Exception as e:
                last_error = e
                _stat(f"{fname}|error")
                if _is_rate_limit(e):
                    _cooldown_from_error(fname, e)
                    break
                if is_permanent_error(e):
                    logger.warning(f"Gemini vision permanent failure on {current_model}: {type(e).__name__}")
                    break
                if attempt + 1 < max_attempts:
                    delay = compute_backoff_delay(attempt, base_delay, max_delay, e)
                    logger.warning(f"Gemini vision transient error ({type(e).__name__}), retry {attempt + 1}/{max_attempts}")
                    time.sleep(delay)
                else:
                    logger.warning(f"Gemini vision error with {current_model} after {max_attempts} attempts: {e}")

    if key:
        stale = ai_cache.cache_get(None, key, allow_stale=True)
        if stale is not None:
            _stat("stale_served")
            return stale
    return {"error": str(last_error) if last_error else "no vision provider available"}
