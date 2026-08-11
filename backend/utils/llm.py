import json
import time
from typing import Dict, Any, Optional

import google.generativeai as genai
from config import settings
from .logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Multi-provider LLM Router
#
# One key per provider, each used for what it's best at:
#   - Groq       -> fast JSON parsing / extraction   (task_type="parsing")
#   - OpenRouter -> heavy long-form text / overflow  (task_type="heavy_text")
#   - Ollama     -> zero-cost local simple tasks     (task_type="simple")
#   - Gemini     -> strictly vision / image inputs   (task_type="vision")
#
# `generate_content(prompt, context, task_type=...)` routes automatically and
# falls back across providers on rate-limit / failure. The public signature is
# unchanged so all existing agents keep working.
# ---------------------------------------------------------------------------

api_key = settings.GEMINI_API_KEY

if api_key:
    try:
        genai.configure(api_key=api_key)
        logger.info("Configured Google Generative AI (Gemini)")
    except Exception as e:
        logger.error(f"Failed to initialize Gemini client: {e}")
else:
    logger.warning("No GEMINI_API_KEY provided.")


# --- Lazy client factories (imported/constructed only when first needed) ---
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
            _groq_client = Groq(api_key=settings.GROQ_API_KEY)
        except Exception as e:
            logger.warning(f"Groq client unavailable: {e}")
            return None
    return _groq_client


def _get_openai_client(base_url: str, key: str):
    from openai import OpenAI
    return OpenAI(base_url=base_url, api_key=key)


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


def _is_rate_limit(err: Exception) -> bool:
    s = str(err).lower()
    return "429" in s or "rate limit" in s or "rate_limit" in s or "quota" in s


def _extract_json(text: str) -> Dict[str, Any]:
    """Parse JSON from an LLM reply, tolerating markdown fences / extra prose."""
    content = text.strip()
    # Strip ```json ... ``` fences if present.
    if content.startswith("```"):
        lines = content.splitlines()
        # drop first and last fence lines
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        content = "\n".join(lines).strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        # Last resort: grab the first {...} block.
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(content[start:end + 1])
        raise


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
    resp = model.generate_content(
        f"INPUT_DATA:\n{context}",
        generation_config=genai.GenerationConfig(
            temperature=0.2, response_mime_type="application/json"
        ),
    )
    return resp.text


# Provider chains per task type, in priority order.
_CHAINS = {
    "parsing": [_call_groq, _call_openrouter, _call_gemini_text],
    "heavy_text": [_call_openrouter, _call_groq, _call_gemini_text],
    "simple": [_call_ollama, _call_groq, _call_openrouter, _call_gemini_text],
    "default": [_call_groq, _call_openrouter, _call_gemini_text],
}


def generate_content(prompt: str, context: str, model: str = None,
                     task_type: str = "default") -> Dict[str, Any]:
    """
    Route a text/JSON generation request to the best available provider.

    Args:
        prompt: System/instruction prompt.
        context: User input / data context.
        model: Ignored (kept for backward compatibility).
        task_type: One of 'parsing', 'heavy_text', 'simple', 'default'.

    Returns:
        Parsed JSON dictionary from the LLM response, or {"error": ...}.
    """
    chain = _CHAINS.get(task_type, _CHAINS["default"])
    last_error: Optional[Exception] = None

    for fn in chain:
        try:
            logger.info(f"LLM[{task_type}] via {fn.__name__}")
            raw = fn(prompt, context)
            return _extract_json(raw)
        except Exception as e:
            last_error = e
            if _is_rate_limit(e):
                logger.warning(f"{fn.__name__} rate-limited; trying next provider")
                time.sleep(1)  # brief backoff before falling through
            else:
                logger.warning(f"{fn.__name__} failed: {e}; trying next provider")

    logger.error(f"All LLM providers failed for task_type={task_type}: {last_error}")
    return {"error": str(last_error) if last_error else "no provider available"}


def generate_content_with_image(prompt: str, image_bytes: bytes, mime_type: str, model: str = None) -> Dict[str, Any]:
    """
    Generates content using Google Gemini with an image input.
    """
    if not api_key:
        logger.warning("Gemini client not initialized (missing API key?)")
        return {"error": "LLM client not initialized"}

    target_model = model or settings.LLM_MODEL
    
    fallback_models = [target_model, "gemini-2.0-flash", "gemini-flash-latest"]
    models_to_try = []
    for m in fallback_models:
        if m not in models_to_try:
            models_to_try.append(m)

    last_error = None
    
    for current_model in models_to_try:
        try:
            logger.info(f"Calling Gemini Vision model: {current_model}")
            
            gemini_model = genai.GenerativeModel(
                current_model,
                system_instruction=prompt,
            )
            
            image_part = {
                "mime_type": mime_type,
                "data": image_bytes
            }
            
            response = gemini_model.generate_content(
                [image_part, "Extract the data according to the system instructions."],
                generation_config=genai.GenerationConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                )
            )
            
            content = response.text.strip()
            logger.debug(f"Gemini Vision response from {current_model}: {content}")
            
            return json.loads(content)
            
        except Exception as e:
            logger.warning(f"Gemini API error with {current_model}: {e}. Trying fallback if available...")
            last_error = e

    logger.error(f"All models failed. Last error: {last_error}")
    return {"error": str(last_error)}
