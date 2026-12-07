# backend/services/pitchdeck_service.py
from typing import Dict
from datetime import datetime, timezone
from sqlmodel import Session, select
from models.business import Business
from models.transaction import Transaction
from models.invoice import Invoice
from agents.pitchdeck_agent import generate_pitchdeck_outline


def compute_business_metrics(session: Session, business_id: int) -> Dict:
    # Basic business info
    business = session.get(Business, business_id)
    if not business:
        raise ValueError("Business not found")

    def month_key(y, m):
        return f"{y}-{m:02d}"

    monthly_revenue = {}
    monthly_outflow = {}
    total_inflow_last_3m = 0.0
    total_outflow_last_3m = 0.0

    # grab all tx for last ~100 days
    stmt = select(Transaction).where(Transaction.business_id == business_id)
    txs = session.exec(stmt).all()

    for t in txs:
        key = month_key(t.date.year, t.date.month)
        if t.direction == "inflow":
            monthly_revenue[key] = monthly_revenue.get(key, 0.0) + t.amount
        elif t.direction == "outflow":
            monthly_outflow[key] = monthly_outflow.get(key, 0.0) + t.amount

    # A better way to calculate total inflow/outflow last 3 months
    last_keys = sorted(list(set(month_key(t.date.year, t.date.month) for t in txs)))[-3:]
    for t in txs:
        if month_key(t.date.year, t.date.month) in last_keys:
            if t.direction == "inflow":
                total_inflow_last_3m += t.amount
            elif t.direction == "outflow":
                total_outflow_last_3m += t.amount

    # very rough growth calculation: last month vs previous month
    revenue_growth_percent = None
    if len(last_keys) >= 2:
        last = monthly_revenue.get(last_keys[-1], 0.0)
        prev = monthly_revenue.get(last_keys[-2], 0.0)
        if prev > 0:
            revenue_growth_percent = (last - prev) / prev * 100

    # Overdue receivables: confirmed inflow invoices past their due date that
    # haven't been paid (the legacy `status == "overdue"` value is honoured too).
    now_utc = datetime.now(timezone.utc)
    stmt_inv = select(Invoice).where(
        Invoice.business_id == business_id,
        Invoice.direction == "inflow",
        Invoice.status != "rejected",
    )
    overdue_amount = 0.0
    for inv in session.exec(stmt_inv).all():
        if inv.payment_status == "paid":
            continue
        due = inv.due_date
        if due is None:
            continue
        if due.tzinfo is None:
            due = due.replace(tzinfo=timezone.utc)
        is_overdue = now_utc > due or inv.status == "overdue" or inv.payment_status == "overdue"
        if is_overdue:
            paid = getattr(inv, "paid_amount", 0.0) or 0.0
            overdue_amount += max(0.0, inv.total_amount - paid)

    metrics = {
        "business_id": business.id,
        "business_name": business.name,
        "industry": getattr(business, "industry", None),
        "location": getattr(business, "location", None),
        "monthly_revenue": monthly_revenue,
        "monthly_outflow": monthly_outflow,
        "total_inflow_last_3m": total_inflow_last_3m,
        "total_outflow_last_3m": total_outflow_last_3m,
        "revenue_growth_percent": revenue_growth_percent,
        "overdue_amount": overdue_amount,
        # Extend later with: top customers, margins, etc.
    }
    return metrics


def create_pitchdeck(session: Session, business_id: int, refresh: bool = False) -> Dict:
    """Investor deck for a business.

    Decks are cached for ~24h (day-bucketed) because nothing about them needs
    to be real-time. Pass refresh=True to force regeneration.
    """
    from services.ai_cache import make_key, cache_get, cache_put, single_flight, day_bucket

    key = make_key("pitchdeck", business_id, day_bucket(24))
    if not refresh:
        cached = cache_get(None, key, allow_stale=True)
        if cached is not None:
            return cached

    def produce():
        metrics = compute_business_metrics(session, business_id)
        deck = generate_pitchdeck_outline(metrics)
        if isinstance(deck, dict) and "error" not in deck:
            cache_put(None, key, "pitchdeck", deck, ttl_seconds=24 * 3600,
                      business_id=business_id)
        return deck

    return single_flight(key, produce, wait_timeout=60)
