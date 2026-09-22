from fastapi import APIRouter, Depends

try:
    from utils.auth import get_current_business_id
    from utils.llm import get_ai_usage_snapshot
    from config import settings
except ImportError:
    from ..utils.auth import get_current_business_id
    from ..utils.llm import get_ai_usage_snapshot
    from ..config import settings

router = APIRouter()


@router.get("/usage")
def ai_usage(current_business_id: int = Depends(get_current_business_id)):
    """Operational view of the AI layer: call counts, cache hits,
    cooldowns and daily ceilings. Requires authentication."""
    snapshot = get_ai_usage_snapshot()
    snapshot["limits"] = {
        "gemini_daily": settings.AI_DAILY_LIMIT_GEMINI,
        "groq_daily": settings.AI_DAILY_LIMIT_GROQ,
        "openrouter_daily": settings.AI_DAILY_LIMIT_OPENROUTER,
    }
    return snapshot
