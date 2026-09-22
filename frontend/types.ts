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
}

export interface InsightsResponse {
    insights: Insight[];
}

type InsightPayload = Partial<Insight> & { actionable_advice?: string };

export function normalizeInsights(payload: unknown): Insight[] {
    if (!Array.isArray(payload)) return [];

    return payload.map((item): Insight => {
        const insight = item as InsightPayload;
        return {
            type: insight.type ?? 'insight',
            severity: insight.severity ?? 'low',
            title: insight.title ?? 'Financial insight',
            description: insight.description ?? '',
            call_to_action: insight.call_to_action ?? insight.actionable_advice ?? 'Review this insight',
        };
    });
}

export interface ForecastResponse {
    summary: string;
    trend: 'improving' | 'stable' | 'declining';
    recommendations: string[];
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
    slides: Slide[];
}
