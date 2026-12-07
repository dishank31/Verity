# backend/routers/webhooks.py
from fastapi import APIRouter, Form, Request, HTTPException
from fastapi.responses import PlainTextResponse

try:
    from config import settings
    from utils.logger import get_logger
except ImportError:
    from ..config import settings
    from ..utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()


def _validate_twilio_signature(request: Request, form: dict) -> bool:
    """Validate X-Twilio-Signature per Twilio's spec.

    Skipped only when no TWILIO_AUTH_TOKEN is configured (local dev / mock mode).
    """
    auth_token = settings.TWILIO_AUTH_TOKEN
    if not auth_token:
        if settings.IS_PRODUCTION:
            logger.error("TWILIO_AUTH_TOKEN not configured in production; rejecting webhook.")
            return False
        return True
    try:
        from twilio.request_validator import RequestValidator
        validator = RequestValidator(auth_token)
        signature = request.headers.get("X-Twilio-Signature", "")
        # Twilio signs the full public URL; behind proxies prefer the forwarded host.
        url = str(request.url)
        forwarded_proto = request.headers.get("x-forwarded-proto")
        if forwarded_proto:
            url = url.replace("http://", f"{forwarded_proto}://", 1)
        return validator.validate(url, form, signature)
    except Exception as e:
        logger.error(f"Twilio signature validation error: {e}")
        return False


@router.post("/whatsapp")
async def whatsapp_webhook(
    request: Request,
    From: str = Form(..., alias="From"),
    Body: str = Form(..., alias="Body"),
):
    form = {k: v for k, v in (await request.form()).items()}
    if not _validate_twilio_signature(request, form):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature.")

    logger.info(f"[INCOMING WHATSAPP] From={From} Body={Body[:200]}")
    # TODO: run AI to categorize the reply or update invoice payment status.
    return PlainTextResponse("OK")
