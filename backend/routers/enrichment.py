from fastapi import APIRouter, Depends
from schemas.enrichment import LedgerMatchRequest, LedgerMatchResponse
from agents.enrichment_agent import match_ledger_entry
from utils.auth import get_current_business_id

router = APIRouter()

@router.post("/match", response_model=LedgerMatchResponse)
def match_ledger(payload: LedgerMatchRequest,
                 current_business_id: int = Depends(get_current_business_id)):
    result = match_ledger_entry(payload.transaction, payload.ledger_context)
    return {"match_result": result}
