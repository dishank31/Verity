"""Deterministic financial computations.

Numbers shown to users are ALWAYS computed here, from relational data.
The LLM may narrate these numbers, but it never produces them.
"""
from typing import Dict, List, Optional


def monthly_series(monthly_revenue: Dict[str, float],
                   monthly_outflow: Dict[str, float]) -> List[Dict]:
    """Merge inflow/outflow dicts into an oldest-first series."""
    months = sorted(set(monthly_revenue) | set(monthly_outflow))
    return [
        {
            "month": m,
            "inflow": round(monthly_revenue.get(m, 0.0), 2),
            "outflow": round(monthly_outflow.get(m, 0.0), 2),
        }
        for m in months
    ]


def project_next_month(series: List[Dict]) -> Optional[Dict]:
    """Weighted projection of next month's in/out.

    Recent months count more: within a 3-month window the most recent month
    carries triple the weight of the oldest. Returns None when there isn't
    enough history to say anything honest.
    """
    usable = [m for m in series if m["inflow"] or m["outflow"]]
    if not usable:
        return None

    window = usable[-3:]
    n = len(window)
    total_in = sum(m["inflow"] * (n - i) for i, m in enumerate(reversed(window)))
    total_out = sum(m["outflow"] * (n - i) for i, m in enumerate(reversed(window)))
    weight_sum = n * (n + 1) / 2

    last = usable[-1]
    proj_in = total_in / weight_sum
    proj_out = total_out / weight_sum

    trend = "steady"
    if len(usable) >= 2 and usable[-2]["inflow"] > 0:
        change = (last["inflow"] - usable[-2]["inflow"]) / usable[-2]["inflow"]
        if change >= 0.05:
            trend = "improving"
        elif change <= -0.05:
            trend = "declining"

    return {
        "next_month_inflow": round(proj_in, 2),
        "next_month_outflow": round(proj_out, 2),
        "expected_net": round(proj_in - proj_out, 2),
        "trend": trend,
        "basis_months": len(usable[-3:]),
    }


def cash_runway_months(net_balance: float, avg_monthly_outflow: float) -> Optional[float]:
    """How many months the current surplus covers at typical spending."""
    if avg_monthly_outflow <= 0:
        return None
    months = net_balance / avg_monthly_outflow
    return round(max(0.0, min(months, 24.0)), 1)


def growth_percent(series: List[Dict]) -> Optional[float]:
    """Month-over-month change of money coming in, as a percentage."""
    if len(series) < 2:
        return None
    prev = series[-2]["inflow"]
    if prev <= 0:
        return None
    return round((series[-1]["inflow"] - prev) / prev * 100, 1)
