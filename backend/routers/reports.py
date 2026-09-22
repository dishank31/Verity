from fastapi import APIRouter, Depends
from schemas.reports import FinancialReportRequest, FinancialReportResponse
from agents.report_agent import generate_financial_report
from utils.auth import get_current_business_id

router = APIRouter()

@router.post("/financial", response_model=FinancialReportResponse)
def generate_report(payload: FinancialReportRequest,
                    current_business_id: int = Depends(get_current_business_id)):
    result = generate_financial_report(payload.metrics)
    return {"report": result}
