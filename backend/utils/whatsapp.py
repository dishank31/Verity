# backend/utils/whatsapp.py
from twilio.rest import Client

try:
    from config import settings
    from .logger import get_logger
except ImportError:
    from ..config import settings
    from .logger import get_logger

logger = get_logger(__name__)

_client = None


def _get_client() -> Client | None:
    """Lazily create the Twilio client; None when credentials aren't configured."""
    global _client
    if _client is None:
        if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
            _client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        else:
            logger.warning("Twilio credentials not configured; WhatsApp sends will be mocked.")
    return _client


def send_whatsapp_message(to_phone_e164: str, message: str):
    """
    to_phone_e164: phone number in E.164 with optional 'whatsapp:' prefix, e.g. '+919876543210'
    message: text body
    """
    client = _get_client()
    if client is None:
        # For dev/demo when keys are missing — never claim a real send.
        logger.info(f"[MOCK WHATSAPP] To: {to_phone_e164} | Message: {message[:80]}…")
        return {"status": "mock", "to": to_phone_e164, "body": message}

    try:
        from_ = settings.TWILIO_WHATSAPP_FROM or "whatsapp:+14155238886"
        msg = client.messages.create(
            from_=from_,
            to=to_phone_e164 if to_phone_e164.startswith("whatsapp:") else f"whatsapp:{to_phone_e164}",
            body=message,
        )
        logger.info(f"Sent WhatsApp message SID={msg.sid} to {msg.to}")
        return {"status": "sent", "sid": msg.sid, "to": msg.to}
    except Exception as e:
        logger.error(f"Error sending WhatsApp message: {e}")
        return {"status": "error", "error": str(e)}
