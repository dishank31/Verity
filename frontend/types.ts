export interface MonthlyFlow {
    month: string;
    label: string;
    inflow: number;
    outflow: number;
}

export interface CashflowSummary {
    total_inflow: number;
    total_outflow: number;
    net_balance: number;
    monthly_in: MonthlyFlow[];
    overdue_amount: number;
}

export interface Insight {
    type: string;
    severity: 'low' | 'medium' | 'high';
    title: string;
    description: string;
    call_to_action: string;
    actionable_advice?: string;
    source?: 'computed' | 'ai';
}

export interface InsightsResponse {
    insights: Insight[];
}

type InsightPayload = Partial<Insight> & { actionable_advice?: string };

export function normalizeInsights(payload: unknown): Insight[] {
    if (!Array.isArray(payload)) return [];

    return payload.map((item): Insight => {
        const insight = item as InsightPayload;
        const cta = insight.call_to_action ?? insight.actionable_advice ?? 'Review this insight';
        return {
            type: insight.type ?? 'insight',
            severity: insight.severity ?? 'low',
            title: insight.title ?? 'Financial insight',
            description: insight.description ?? '',
            call_to_action: cta,
            actionable_advice: insight.actionable_advice ?? cta,
            source: insight.source,
        };
    });
}

export interface ForecastResponse {
    summary: string;
    trend: 'improving' | 'stable' | 'steady' | 'declining';
    recommendations: string[];
    ai_status?: string;
}

export interface SendReminderRequest {
    business_id: number;
    customer_name: string;
    customer_phone: string;
    invoice_number: string;
    amount_due: number;
    due_date: string;
    days_overdue: number;
    preferred_tone: string;
    preferred_language: string;
}

export interface ReminderResponse {
    message: string;
    delivery: {
        status: 'mock' | 'sent' | 'error';
        to: string;
        body: string;
        sid?: string;
        error?: string;
    };
}

export interface PitchdeckRequest {
    business_id: number;
}

export interface Slide {
    title: string;
    bullets: string[];
}

export interface PitchdeckResponse {
    title: string;
    subtitle?: string | null;
    slides: Slide[];
    ai_status?: string;
}

export interface InvoiceLineItem {
    description: string;
    quantity?: number | null;
    unit_price?: number | null;
    tax_percentage?: number | null;
    tax_amount?: number | null;
    total_amount?: number | null;
}

export interface ExtractedInvoice {
    id?: number;
    counterparty_name?: string | null;
    counterparty_type?: string | null;
    seller_name?: string | null;
    seller_gstin?: string | null;
    buyer_name?: string | null;
    buyer_gstin?: string | null;
    invoice_number?: string | null;
    issue_date?: string | null;
    due_date?: string | null;
    currency?: string;
    subtotal?: number | null;
    tax_amount?: number | null;
    cgst?: number | null;
    sgst?: number | null;
    igst?: number | null;
    discount?: number | null;
    total_amount: number;
    payment_status?: string;
    line_items?: InvoiceLineItem[] | null;
    validation_warnings?: string[] | null;
    notes?: string | null;
}

export interface JobStatusResponse {
    job_id: string;
    business_id: number;
    job_type: string;
    status: 'pending' | 'processing' | 'completed' | 'failed';
    attempts: number;
    max_attempts: number;
    error_message?: string | null;
}

export interface JobResultResponse {
    job_id: string;
    job_type: string;
    status: 'pending' | 'processing' | 'completed' | 'failed';
    result?: {
        request_id?: string;
        status?: string;
        validation_status?: string;
        invoice_id?: number | null;
        duplicate_detected?: boolean;
        extracted_invoice?: ExtractedInvoice | null;
        invoice?: ExtractedInvoice | null;
        validation_warnings?: string[];
        error?: string | null;
    } | null;
    error_message?: string | null;
}
