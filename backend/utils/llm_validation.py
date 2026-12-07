"""Centralized LLM output extraction, Pydantic v2 validation, and retry helpers."""
import json
import random
import re
from typing import Any, Dict, List, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

_RETRY_DELAY_RE = re.compile(r"retry in\s*([0-9]+(?:\.[0-9]+)?)\s*s", re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*\n?(.*?)\n?```", re.DOTALL | re.IGNORECASE)


class LLMValidationError(ValueError):
    """Raised when raw LLM output cannot be parsed or fails Pydantic validation."""

    def __init__(self, message: str, errors: Optional[List[Dict[str, Any]]] = None, raw_preview: str = ""):
        super().__init__(message)
        self.message = message
        self.errors = errors or []
        self.raw_preview = raw_preview[:200]


def extract_json_text(raw_output: str) -> str:
    """Extract clean JSON text from raw LLM output, stripping Markdown fences and prose."""
    if raw_output is None or not isinstance(raw_output, str):
        raise LLMValidationError("Empty or non-string LLM output.")

    content = raw_output.strip()
    if not content:
        raise LLMValidationError("LLM returned an empty response.")

    # Prefer content inside ```json ... ``` or ``` ... ``` fences if present.
    fence_match = _FENCE_RE.search(content)
    if fence_match:
        fenced = fence_match.group(1).strip()
        if fenced:
            content = fenced
    elif content.startswith("```"):
        lines = content.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        content = "\n".join(lines).strip()

    if not content:
        raise LLMValidationError("LLM returned empty content inside markdown fence.")

    # Check if already valid JSON
    try:
        json.loads(content)
        return content
    except json.JSONDecodeError:
        pass

    # Locate outermost JSON object or array
    obj_start = content.find("{")
    obj_end = content.rfind("}")
    arr_start = content.find("[")
    arr_end = content.rfind("]")

    candidates = []
    if obj_start != -1 and obj_end > obj_start:
        candidates.append((obj_start, content[obj_start:obj_end + 1]))
    if arr_start != -1 and arr_end > arr_start:
        candidates.append((arr_start, content[arr_start:arr_end + 1]))

    candidates.sort(key=lambda item: item[0])
    for _, candidate in candidates:
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            continue

    raise LLMValidationError(
        "LLM output did not contain valid JSON.",
        raw_preview=content,
    )


def extract_json_dict(raw_output: str) -> Dict[str, Any]:
    """Parse raw LLM text into a JSON dict."""
    json_text = extract_json_text(raw_output)
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise LLMValidationError(f"Invalid JSON: {exc}", raw_preview=json_text) from exc
    if not isinstance(data, dict):
        raise LLMValidationError(
            f"Expected JSON object, got {type(data).__name__}.",
            raw_preview=json_text,
        )
    return data


def parse_and_validate_llm_output(raw_output: Any, response_model: Type[T]) -> T:
    """Safely parse raw LLM output (str or dict) and validate against a Pydantic v2 model."""
    if raw_output is None:
        raise LLMValidationError("LLM returned None.")

    if isinstance(raw_output, response_model):
        return raw_output

    if isinstance(raw_output, str):
        json_text = extract_json_text(raw_output)
        try:
            return response_model.model_validate_json(json_text)
        except ValidationError as exc:
            structured = [
                {
                    "loc": ".".join(str(p) for p in err.get("loc", ())),
                    "msg": err.get("msg", "Validation error"),
                    "type": err.get("type", "value_error"),
                }
                for err in exc.errors()
            ]
            raise LLMValidationError(
                f"Response failed schema validation for {response_model.__name__}.",
                errors=structured,
                raw_preview=json_text,
            ) from exc

    if isinstance(raw_output, dict):
        if "error" in raw_output and len(raw_output) <= 2:
            raise LLMValidationError(f"LLM returned error payload: {raw_output.get('error')}")
        try:
            return response_model.model_validate(raw_output)
        except ValidationError as exc:
            structured = [
                {
                    "loc": ".".join(str(p) for p in err.get("loc", ())),
                    "msg": err.get("msg", "Validation error"),
                    "type": err.get("type", "value_error"),
                }
                for err in exc.errors()
            ]
            raise LLMValidationError(
                f"Response failed schema validation for {response_model.__name__}.",
                errors=structured,
                raw_preview=str(raw_output),
            ) from exc

    raise LLMValidationError(f"Unsupported LLM output type: {type(raw_output).__name__}")


def is_permanent_error(err: Exception) -> bool:
    """Return True for non-retryable permanent errors (auth/credentials/config)."""
    msg = str(err).lower()
    permanent_markers = (
        "not configured",
        "not initialized",
        "invalid api key",
        "api_key_invalid",
        "api key not valid",
        "incorrect api key",
        "authentication",
        "unauthorized",
        "permission_denied",
        "permission denied",
        "401",
        "403",
        "invalid_request_error",
        "unsupported",
    )
    return any(marker in msg for marker in permanent_markers)


def compute_backoff_delay(
    attempt: int,
    base_delay: float = 0.5,
    max_delay: float = 8.0,
    err: Optional[Exception] = None,
) -> float:
    """Exponential backoff with jitter, bounded by max_delay and respecting short provider hints."""
    if err is not None:
        m = _RETRY_DELAY_RE.search(str(err))
        if m:
            hinted = float(m.group(1))
            return min(max_delay, max(0.0, hinted))
    exp = min(max_delay, base_delay * (2 ** max(0, attempt)))
    jitter = random.uniform(0.0, exp * 0.5)
    return min(max_delay, exp * 0.5 + jitter)
