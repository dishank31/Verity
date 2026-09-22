# backend/routers/actions.py
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlmodel import Session

try:
    from db import get_session
    from agents import reminder_agent
    from utils.whatsapp import send_whatsapp_message
    from utils.logger import get_logger
    from utils.auth import get_current_business_id
except ImportError:
    from ..db import get_session
    from ..agents import reminder_agent
    from ..utils.whatsapp import send_whatsapp_message
    from ..utils.logger import get_logger
    from ..utils.auth import get_current_business_id

logger = get_logger(__name__)
router = APIRouter()

# E.164: optional + followed by 8-15 digits.
_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


class SendReminderRequest(BaseModel):
    customer_name: str
    customer_phone: str   # in E.164, e.g. +9198xxxxxxx
    invoice_number: str
    amount_due: float
    due_date: str         # ISO date string "2025-01-15"
    days_overdue: int | None = None
    preferred_tone: str = "friendly"
    preferred_language: str = "English/Hinglish"

    @field_validator("customer_phone")
    @classmethod
    def _valid_phone(cls, v: str) -> str:
        v = v.strip()
        if not _E164_RE.match(v):
            raise ValueError("Phone must be in E.164 format, e.g. +919876543210.")
        return v


class SendReminderResponse(BaseModel):
    message: str
    delivery: dict


@router.post("/send_whatsapp_reminder", response_model=SendReminderResponse)
def send_whatsapp_reminder(payload: SendReminderRequest,
                           session: Session = Depends(get_session),
                           current_business_id: int = Depends(get_current_business_id)):
    from models.business import Business
    business = session.get(Business, current_business_id)
    if business is None:
        raise HTTPException(status_code=403, detail="No business associated with this account.")

    # 1. Build context for agent — business always comes from the authenticated session,
    #    never from the client payload (prevents spoofing another business's name).
    context = {
        "business_name": business.name,
        "customer_name": payload.customer_name,
        "invoice_number": payload.invoice_number,
        "amount_due": payload.amount_due,
        "due_date": payload.due_date,
        "days_overdue": payload.days_overdue,
        "preferred_tone": payload.preferred_tone,
        "preferred_language": payload.preferred_language,
    }

    # 2. Call AI agent to generate message text.
    # Short TTL doubles as double-click protection: pressing Send twice
    # doesn't draft twice or send twice.
    logger.info(f"Generating reminder for invoice {payload.invoice_number}")
    try:
        agent_result = reminder_agent.generate_payment_reminder(context, cache_ttl=300)
        message = agent_result.get("message")
        if not message:
            raise ValueError("Agent did not return 'message'")
    except Exception as e:
        logger.error(f"reminder_agent failed: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating reminder: {e}")

    # 3. Send via WhatsApp
    delivery = send_whatsapp_message(payload.customer_phone, message)

    return SendReminderResponse(message=message, delivery=delivery)
