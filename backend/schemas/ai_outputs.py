from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator

from schemas.invoice import InvoiceLineItemSchema, InvoiceParsingResponse  # noqa: F401


class ParsedTransactionInvoiceRef(BaseModel):
    has_invoice: bool = False
    invoice_number: Optional[str] = None
    due_date: Optional[str] = None


class TransactionParsingResponse(BaseModel):
    direction: Literal["inflow", "outflow"] = "inflow"
    amount: float = Field(ge=0)
    currency: str = "INR"
    method: Literal["upi", "pos", "cash", "bank", "bank_transfer", "other"] = "other"
    counterparty_name: Optional[str] = None
    category: str = "other"
    invoice: ParsedTransactionInvoiceRef = Field(default_factory=ParsedTransactionInvoiceRef)
    notes: Optional[str] = None
    parsing_error: Optional[str] = None
    ai_status: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def _coerce(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        if out.get("direction") not in ("inflow", "outflow"):
            out["direction"] = "inflow"
        if out.get("method") not in ("upi", "pos", "cash", "bank", "bank_transfer", "other"):
            out["method"] = "other"
        if out.get("invoice") is None:
            out["invoice"] = {"has_invoice": False}
        if not out.get("currency"):
            out["currency"] = "INR"
        if not out.get("category"):
            out["category"] = "other"
        return out


class CSVMappingResponse(BaseModel):
    date_column: Optional[str] = None
    amount_column: Optional[str] = None
    description_column: Optional[str] = None
    category_column: Optional[str] = None
    direction_column: Optional[str] = None


class ContactMatchSchema(BaseModel):
    contact_id: Optional[int] = None
    match_type: Literal["exact", "fuzzy", "new"] = "new"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class InvoiceMatchSchema(BaseModel):
    invoice_id: Optional[int] = None
    match_type: Literal["exact", "fuzzy", "none"] = "none"


class LedgerMatchResponse(BaseModel):
    contact_match: ContactMatchSchema = Field(default_factory=ContactMatchSchema)
    invoice_match: InvoiceMatchSchema = Field(default_factory=InvoiceMatchSchema)
    ai_status: Optional[str] = None


class TransactionCategoryResponse(BaseModel):
    category: str
    sub_category: Optional[str] = None
    tax_code: Optional[str] = None
    ai_status: Optional[str] = None


class ForecastExplanationResponse(BaseModel):
    summary: str
    key_drivers: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    trend: Optional[str] = None
    projection: Optional[Dict[str, Any]] = None
    ai_status: Optional[str] = None


class InsightItemSchema(BaseModel):
    type: str = "cashflow"
    severity: Literal["high", "medium", "low"] = "low"
    title: str
    description: str
    call_to_action: Optional[str] = None
    actionable_advice: Optional[str] = None
    source: Optional[str] = None

    @model_validator(mode="after")
    def _sync_cta(self) -> "InsightItemSchema":
        if not self.call_to_action and self.actionable_advice:
            self.call_to_action = self.actionable_advice
        elif not self.actionable_advice and self.call_to_action:
            self.actionable_advice = self.call_to_action
        return self


class InsightResponse(BaseModel):
    insights: List[InsightItemSchema] = Field(default_factory=list)
    ai_status: Optional[str] = None


class ReminderResponse(BaseModel):
    message: str = Field(min_length=1)
    ai_status: Optional[str] = None


class ReportSectionSchema(BaseModel):
    title: str
    content: str


class FinancialReportResponse(BaseModel):
    executive_summary: str
    credit_score_rationale: str
    sections: List[ReportSectionSchema] = Field(default_factory=list)
    ai_status: Optional[str] = None


class LatePaymentRiskItem(BaseModel):
    invoice_id: Optional[int] = None
    risk_score: float = Field(ge=0.0, le=1.0)
    reason: str


class DemandSignalItem(BaseModel):
    product_category: str
    trend: str
    confidence: float = Field(ge=0.0, le=1.0)


class RiskAnalysisResponse(BaseModel):
    late_payment_risk: List[LatePaymentRiskItem] = Field(default_factory=list)
    high_demand_signals: List[DemandSignalItem] = Field(default_factory=list)
    ai_status: Optional[str] = None


class PitchdeckSlideSchema(BaseModel):
    title: str
    bullets: List[str] = Field(default_factory=list)


class PitchdeckResponse(BaseModel):
    title: str
    subtitle: Optional[str] = ""
    slides: List[PitchdeckSlideSchema] = Field(default_factory=list)
    ai_status: Optional[str] = None


class ResearchQueriesResponse(BaseModel):
    queries: List[str] = Field(min_length=1)


class ResearchInsightItemSchema(BaseModel):
    category: str = "trend"
    title: str
    summary: str
    relevance: str = "medium"
    source_url: Optional[str] = ""
    actionable_suggestion: str = ""


class ResearchAnalysisResponse(BaseModel):
    market_insights: List[ResearchInsightItemSchema] = Field(default_factory=list)
    industry_outlook: str = ""
    key_competitors: List[str] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    ai_status: Optional[str] = None
