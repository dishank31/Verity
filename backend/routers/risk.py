from fastapi import APIRouter, Depends
from schemas.risk import RiskAnalysisRequest, RiskAnalysisResponse
from agents.risk_agent import analyze_risk_and_demand
from utils.auth import get_current_business_id

router = APIRouter()

@router.post("/analyze", response_model=RiskAnalysisResponse)
def analyze_risk(payload: RiskAnalysisRequest,
                 current_business_id: int = Depends(get_current_business_id)):
    result = analyze_risk_and_demand(payload.history, payload.context)
    return {"risk_analysis": result}
