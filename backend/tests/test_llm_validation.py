"""Unit tests for centralized LLM output validation, bounded retries, and agent contracts."""
import json
import pytest

from schemas.ai_outputs import (
    CSVMappingResponse,
    FinancialReportResponse,
    ForecastExplanationResponse,
    InsightResponse,
    LedgerMatchResponse,
    PitchdeckResponse,
    ReminderResponse,
    RiskAnalysisResponse,
    TransactionCategoryResponse,
    TransactionParsingResponse,
)
from schemas.invoice import InvoiceParsingResponse
from utils.llm_validation import (
    LLMValidationError,
    compute_backoff_delay,
    is_permanent_error,
    parse_and_validate_llm_output,
)
import utils.llm as llm


def test_parse_valid_json_string():
    raw = json.dumps({"message": "Please pay ₹500 for INV-1."})
    model = parse_and_validate_llm_output(raw, ReminderResponse)
    assert model.message == "Please pay ₹500 for INV-1."


def test_parse_markdown_wrapped_json():
    raw = """Here is the result:
```json
{
  "date_column": "Txn Date",
  "amount_column": "Amount",
  "description_column": "Narration",
  "category_column": null
}
```
"""
    model = parse_and_validate_llm_output(raw, CSVMappingResponse)
    assert model.date_column == "Txn Date"
    assert model.amount_column == "Amount"


def test_parse_malformed_json_raises():
    with pytest.raises(LLMValidationError):
        parse_and_validate_llm_output("{not valid json", ReminderResponse)


def test_parse_empty_response_raises():
    with pytest.raises(LLMValidationError):
        parse_and_validate_llm_output("   ", ReminderResponse)
    with pytest.raises(LLMValidationError):
        parse_and_validate_llm_output(None, ReminderResponse)


def test_parse_missing_required_fields_raises():
    with pytest.raises(LLMValidationError) as exc_info:
        parse_and_validate_llm_output('{"subtitle": "only"}', PitchdeckResponse)
    assert exc_info.value.errors


def test_permanent_vs_transient_error_classification():
    assert is_permanent_error(RuntimeError("Invalid API key provided (401)")) is True
    assert is_permanent_error(RuntimeError("Groq not configured")) is True
    assert is_permanent_error(TimeoutError("Read timed out")) is False
    assert is_permanent_error(RuntimeError("503 Service Unavailable")) is False


def test_backoff_delay_bounded_and_respects_hint():
    d1 = compute_backoff_delay(0, base_delay=0.5, max_delay=4.0)
    d2 = compute_backoff_delay(5, base_delay=0.5, max_delay=4.0)
    assert 0 <= d1 <= 4.0
    assert 0 <= d2 <= 4.0
    hinted = compute_backoff_delay(0, base_delay=0.5, max_delay=8.0, err=RuntimeError("retry in 2.5s"))
    assert hinted == 2.5


def test_run_chain_retries_transient_error_and_succeeds(monkeypatch):
    llm._provider_cooldown_until.clear()
    llm._daily_counts.clear()
    attempts = {"n": 0}

    def flaky_provider(prompt, context):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise TimeoutError("temporary network timeout")
        return json.dumps({"message": "Recovered on attempt 3"})

    monkeypatch.setattr("time.sleep", lambda _s: None)
    orig = llm._CHAINS["simple"]
    llm._CHAINS["simple"] = [flaky_provider]
    try:
        res = llm._run_chain("simple", "P", "C")
        assert res == {"message": "Recovered on attempt 3"}
        assert attempts["n"] == 3
    finally:
        llm._CHAINS["simple"] = orig


def test_run_chain_does_not_retry_permanent_error(monkeypatch):
    llm._provider_cooldown_until.clear()
    llm._daily_counts.clear()
    attempts = {"n": 0}

    def bad_key_provider(prompt, context):
        attempts["n"] += 1
        raise RuntimeError("401 Unauthorized: invalid API key")

    orig = llm._CHAINS["simple"]
    llm._CHAINS["simple"] = [bad_key_provider]
    try:
        with pytest.raises(RuntimeError):
            llm._run_chain("simple", "P", "C")
        assert attempts["n"] == 1
    finally:
        llm._CHAINS["simple"] = orig


def test_generate_validated_content_retries_validation_failure(monkeypatch):
    calls = {"n": 0}

    def fake_gen(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"wrong_field": 123}  # fails ReminderResponse validation
        return {"message": "Valid reminder"}

    monkeypatch.setattr("time.sleep", lambda _s: None)
    res = llm.generate_validated_content(
        "P", "C", ReminderResponse, max_retries=3, generator_fn=fake_gen
    )
    assert calls["n"] == 2
    assert res["message"] == "Valid reminder"
    assert res["ai_status"] == "ai"


def test_generate_validated_content_stops_after_max_retries(monkeypatch):
    calls = {"n": 0}

    def always_invalid(*args, **kwargs):
        calls["n"] += 1
        return {"bad": "schema"}

    monkeypatch.setattr("time.sleep", lambda _s: None)
    res = llm.generate_validated_content(
        "P", "C", ReminderResponse, max_retries=3, generator_fn=always_invalid
    )
    assert calls["n"] == 3
    assert "error" in res
    assert res["ai_status"] == "failed"


def test_all_agents_return_validated_structures(monkeypatch):
    from agents import (
        csv_agent,
        enrichment_agent,
        forecast_agent,
        insight_agent,
        parser_agent,
        pitchdeck_agent,
        reminder_agent,
        report_agent,
        risk_agent,
    )

    def mock_gen(prompt, context, **kwargs):
        if "financial data parser" in prompt.lower():
            return {"direction": "inflow", "amount": 500.0, "method": "upi", "category": "sales"}
        if "invoice" in prompt.lower() and "total_amount" in prompt:
            return {"invoice_number": "INV-1", "total_amount": 1180.0, "subtotal": 1000.0, "tax_amount": 180.0}
        if "csv" in prompt.lower():
            return {"date_column": "Date", "amount_column": "Amount", "description_column": "Desc"}
        if "contact_match" in prompt:
            return {"contact_match": {"contact_id": 1, "match_type": "exact", "confidence": 0.9}, "invoice_match": {"invoice_id": None, "match_type": "none"}}
        if "sub_category" in prompt:
            return {"category": "utilities", "sub_category": "electricity", "tax_code": "9987"}
        if "forecast" in prompt.lower():
            return {"summary": "Steady flow", "key_drivers": ["Sales"], "recommendations": ["Save"]}
        if "insights" in prompt:
            return {"insights": [{"type": "cashflow", "severity": "low", "title": "Steady", "description": "Good", "call_to_action": "Keep going"}]}
        if "preferred_tone" in prompt:
            return {"message": "Namaste! Reminder for INV-1."}
        if "executive_summary" in prompt:
            return {"executive_summary": "Healthy", "credit_score_rationale": "Strong", "sections": [{"title": "Overview", "content": "OK"}]}
        if "late_payment_risk" in prompt:
            return {"late_payment_risk": [{"invoice_id": 1, "risk_score": 0.2, "reason": "On time"}], "high_demand_signals": []}
        if "slides" in prompt:
            return {"title": "Deck", "subtitle": "Sub", "slides": [{"title": "Intro", "bullets": ["Point 1"]}]}
        return {}

    for mod in (
        parser_agent,
        csv_agent,
        enrichment_agent,
        forecast_agent,
        insight_agent,
        reminder_agent,
        report_agent,
        risk_agent,
        pitchdeck_agent,
    ):
        monkeypatch.setattr(mod, "generate_content", mock_gen)

    tx = parser_agent.parse_transaction_with_ai("Received 500 via UPI")
    assert TransactionParsingResponse.model_validate(tx).amount == 500.0

    inv = parser_agent.parse_invoice_with_ai("Invoice INV-1 Total 1180")
    assert InvoiceParsingResponse.model_validate(inv).total_amount == 1180.0

    csv_m = csv_agent.map_csv_columns_with_ai(["Date", "Amount", "Desc"], [])
    assert CSVMappingResponse.model_validate(csv_m).date_column == "Date"

    lm = enrichment_agent.match_ledger_entry({}, {})
    assert LedgerMatchResponse.model_validate(lm).contact_match.contact_id == 1

    cat = enrichment_agent.categorize_transaction("BESCOM bill", {})
    assert TransactionCategoryResponse.model_validate(cat).category == "utilities"

    fc = forecast_agent.explain_forecast({"projection": {"trend": "steady"}})
    assert ForecastExplanationResponse.model_validate(fc).summary == "Steady flow"

    ins = insight_agent.generate_insights({})
    assert len(InsightResponse.model_validate(ins).insights) == 1

    rem = reminder_agent.generate_payment_reminder({"customer_name": "Ram"})
    assert ReminderResponse.model_validate(rem).message.startswith("Namaste")

    rep = report_agent.generate_financial_report({})
    assert FinancialReportResponse.model_validate(rep).executive_summary == "Healthy"

    rsk = risk_agent.analyze_risk_and_demand([], {})
    assert len(RiskAnalysisResponse.model_validate(rsk).late_payment_risk) == 1

    pd = pitchdeck_agent.generate_pitchdeck_outline({"business_name": "Demo"})
    assert PitchdeckResponse.model_validate(pd).title == "Deck"
