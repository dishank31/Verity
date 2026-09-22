from datetime import datetime, timezone

from models.invoice import Invoice


def recompute_invoice_status(invoice: Invoice) -> None:
    """Derive the workflow status of an invoice from its data.

    Status lifecycle: pending_review -> confirmed | rejected.
    An invoice whose due date has passed and which is still unpaid is
    flagged by payment_status == "overdue" (the ledger-facing signal used
    by metrics/insights), never by flipping the workflow status backwards.
    """
    if invoice.status in ("pending_review", "rejected"):
        return  # nothing to derive yet — user decision pending

    if invoice.due_date is not None:
        due = invoice.due_date if invoice.due_date.tzinfo else invoice.due_date.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if now > due and invoice.payment_status in ("unpaid", "unknown", ""):
            invoice.payment_status = "overdue"
        elif invoice.payment_status == "overdue":
            invoice.payment_status = "unpaid"
