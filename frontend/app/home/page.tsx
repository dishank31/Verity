"use client";

import React, { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import gsap from 'gsap';
import { API } from '../../lib/api';
import { CashflowSummary, Insight, ForecastResponse, MonthlyFlow, normalizeInsights } from '../../types';
import {
    TrendingUp, ArrowRight, Wallet, RefreshCw,
    ReceiptText, AlertTriangle, Sparkles,
} from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import DataIngestion from '../../components/DataIngestion';
import { PageHeader, SectionLabel, Stamp, Stat, formatINR, GhostButton, EmptyState, SkeletonCard, Alert } from '../../components/ui';
import { useBusiness } from '../../lib/useBusiness';

/* The dashboard is not an accounting dashboard.
   It is Verity briefing the owner: what happened, what needs you, what's next. */

const SEVERITY_WORD: Record<string, string> = {
    high: 'Needs attention',
    medium: 'Worth a look',
    low: 'All good',
};

export default function BriefingPage() {
    const router = useRouter();
    const { business, ready } = useBusiness();
    const businessId = business?.id ?? null;
    const [loading, setLoading] = useState(true);
    const [mounted, setMounted] = useState(false);
    const [todayLabel, setTodayLabel] = useState('');

    useEffect(() => {
        setMounted(true);
        setTodayLabel(new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' }));
    }, []);

    const [cashflow, setCashflow] = useState<CashflowSummary | null>(null);
    const [insights, setInsights] = useState<Insight[]>([]);
    const [forecast, setForecast] = useState<ForecastResponse | null>(null);
    const [pendingBills, setPendingBills] = useState(0);
    const [loadFailed, setLoadFailed] = useState(false);

    const heroRef = useRef<HTMLDivElement>(null);
    const attentionRef = useRef<HTMLDivElement>(null);
    const moneyRef = useRef<HTMLDivElement>(null);
    const chartRef = useRef<HTMLDivElement>(null);
    const bottomRef = useRef<HTMLDivElement>(null);

    const loadData = async () => {
        if (businessId == null) return;
        setLoading(true);
        const [cfRes, insRes, fcRes, billsRes] = await Promise.allSettled([
            API.get(`/cashflow/summary/${businessId}`),
            API.get(`/insights/${businessId}`),
            API.get(`/forecast/${businessId}`),
            API.get(`/upload/pending`),
        ]);

        setCashflow(cfRes.status === 'fulfilled' ? cfRes.value.data : null);
        setInsights(insRes.status === 'fulfilled' ? normalizeInsights(insRes.value.data.insights) : []);
        setForecast(fcRes.status === 'fulfilled' ? fcRes.value.data : null);
        setPendingBills(billsRes.status === 'fulfilled' ? billsRes.value.data.pending_count ?? 0 : 0);
        setLoadFailed(
            cfRes.status === 'rejected' && insRes.status === 'rejected' && fcRes.status === 'rejected'
        );
        setLoading(false);
    };

    // Entrance animation once on mount.
    useEffect(() => {
        const tl = gsap.timeline({ defaults: { ease: "power2.out" } });
        if (heroRef.current) tl.fromTo(heroRef.current.children, { y: 20, opacity: 0 }, { y: 0, opacity: 1, duration: 0.55, stagger: 0.07 });
        if (attentionRef.current) tl.fromTo(attentionRef.current.children, { y: 16, opacity: 0 }, { y: 0, opacity: 1, duration: 0.5, stagger: 0.08 }, "-=0.25");
        if (moneyRef.current) tl.fromTo(moneyRef.current.children, { y: 16, opacity: 0 }, { y: 0, opacity: 1, duration: 0.5, stagger: 0.08 }, "-=0.2");
        if (chartRef.current) tl.fromTo(chartRef.current, { y: 16, opacity: 0 }, { y: 0, opacity: 1, duration: 0.5 }, "-=0.15");
        if (bottomRef.current) tl.fromTo(bottomRef.current.children, { y: 16, opacity: 0 }, { y: 0, opacity: 1, duration: 0.5, stagger: 0.08 }, "-=0.15");
    }, []);

    // Load data whenever the authenticated business is known.
    useEffect(() => {
        if (ready && businessId != null) void loadData();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [businessId, ready]);

    /* ---------- Plain-language derivations ---------- */

    const monthly: MonthlyFlow[] = cashflow?.monthly_in ?? [];
    const lastTwo = monthly.slice(-2);
    let receivedLine: string | null = null;
    if (lastTwo.length === 2 && lastTwo[0].inflow > 0) {
        const change = ((lastTwo[1].inflow - lastTwo[0].inflow) / lastTwo[0].inflow) * 100;
        if (change >= 5) receivedLine = `That's ${Math.round(change)}% more than ${lastTwo[0].label || 'last month'}. Things are looking up.`;
        else if (change <= -5) receivedLine = `That's ${Math.abs(Math.round(change))}% less than ${lastTwo[0].label || 'last month'}. A slow month — it happens.`;
        else receivedLine = `About the same as ${lastTwo[0].label || 'last month'}. Steady is good.`;
    }

    const chartHeadline =
        monthly.length >= 2
            ? monthly[monthly.length - 1].inflow >= monthly[0].inflow
                ? 'Your money coming in is growing'
                : 'Money coming in has been uneven lately'
            : null;

    const overdue = cashflow?.overdue_amount ?? 0;

    return (
        <div className="space-y-10">
            {/* ===== GREETING ===== */}
            <div ref={heroRef}>
                <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
                    <div>
                        <div className="flex items-center gap-3 mb-2">
                            <Stamp tone="good">Today&apos;s Briefing</Stamp>
                            {mounted && <span className="text-xs text-ink-faint">{todayLabel}</span>}
                        </div>
                        <h1 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-ink leading-tight">
                            Namaste, <span className="italic text-brand">{business?.owner_name?.split(' ')[0] || business?.name || 'there'}.</span>
                        </h1>
                        <p className="text-ink-soft mt-2 max-w-xl text-[15px] leading-relaxed">
                            Here&apos;s what your munshi found in the books today.
                        </p>
                    </div>
                    <GhostButton onClick={loadData} disabled={loading || businessId == null} aria-label="Refresh data">
                        <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
                        Refresh
                    </GhostButton>
                </div>
                <div className="tear-line mt-6" />
            </div>

            {/* ===== LEVEL 1: WHAT NEEDS YOU TODAY ===== */}
            {loadFailed ? (
                <Alert tone="warning" title="Couldn't reach your books just now" icon={RefreshCw}>
                    Nothing is lost — check your internet and hit Refresh above.
                </Alert>
            ) : (overdue > 0 || pendingBills > 0) ? (
                <div ref={attentionRef} className="space-y-3">
                    <SectionLabel>Needs your attention</SectionLabel>

                    {overdue > 0 && (
                        <button
                            onClick={() => router.push('/actions/send-reminder')}
                            className="card w-full text-left p-5 border-danger/30 bg-danger/5 hover:bg-danger/10 transition-colors flex flex-col sm:flex-row sm:items-center gap-4 fade-up"
                        >
                            <span className="w-11 h-11 rounded-xl bg-danger/10 flex items-center justify-center flex-shrink-0">
                                <AlertTriangle size={20} className="text-danger" />
                            </span>
                            <div className="flex-1 min-w-0">
                                <p className="text-sm font-bold text-ink tnum">
                                    {formatINR(overdue)} is waiting to be collected
                                </p>
                                <p className="text-xs text-ink-soft mt-0.5">
                                    Some customers are past their due date. A polite reminder often does the trick.
                                </p>
                            </div>
                            <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-danger whitespace-nowrap">
                                Send reminder <ArrowRight size={15} />
                            </span>
                        </button>
                    )}

                    {pendingBills > 0 && (
                        <button
                            onClick={() => router.push('/bills')}
                            className="card w-full text-left p-5 border-haldi/40 bg-haldi/10 hover:bg-haldi/15 transition-colors flex flex-col sm:flex-row sm:items-center gap-4 fade-up"
                        >
                            <span className="w-11 h-11 rounded-xl bg-haldi/15 flex items-center justify-center flex-shrink-0">
                                <ReceiptText size={20} className="text-haldi" />
                            </span>
                            <div className="flex-1 min-w-0">
                                <p className="text-sm font-bold text-ink">
                                    {pendingBills} bill{pendingBills !== 1 ? 's' : ''} waiting for your check
                                </p>
                                <p className="text-xs text-ink-soft mt-0.5">
                                    You photographed these bills. Confirm them and they&apos;ll be added to your books.
                                </p>
                            </div>
                            <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-haldi whitespace-nowrap">
                                Review now <ArrowRight size={15} />
                            </span>
                        </button>
                    )}
                </div>
            ) : (
                !loading && (
                    <div className="card p-5 border-brand/25 bg-brand-soft/50 flex items-center gap-3 fade-up">
                        <span className="w-10 h-10 rounded-xl bg-brand/10 flex items-center justify-center flex-shrink-0">
                            <Sparkles size={18} className="text-brand" />
                        </span>
                        <p className="text-sm text-ink-soft">
                            <span className="font-semibold text-ink">All caught up.</span>{' '}
                            Nothing needs your attention right now.
                        </p>
                    </div>
                )
            )}
            {/* ===== LEVEL 2: THE MONEY PICTURE ===== */}
            <div ref={moneyRef} className="space-y-5">
                <SectionLabel>Your money</SectionLabel>

                {loading && !cashflow ? (
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                        <SkeletonCard lines={2} />
                        <SkeletonCard lines={2} />
                        <SkeletonCard lines={2} />
                    </div>
                ) : cashflow ? (
                    <>
                        {/* The one number */}
                        <div className="card ledger-margin relative overflow-hidden fade-up">
                            <div className="pl-12 pr-6 py-7 sm:py-8 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
                                <div>
                                    <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink-faint mb-2">
                                        Money in hand
                                    </p>
                                    <div className="flex items-baseline gap-3 flex-wrap">
                                        <span className="font-display text-4xl sm:text-5xl font-semibold tracking-tight text-ink tnum">
                                            {formatINR(cashflow.net_balance)}
                                        </span>
                                    </div>
                                    <p className="hint-text mt-2">
                                        What remains of the last three months&apos; receipts after paying out.
                                    </p>
                                </div>
                                <div className="flex-shrink-0 self-start sm:self-center">
                                    <div className="w-14 h-14 rounded-full border-2 border-brand/30 bg-brand-soft flex items-center justify-center rotate-[-4deg]">
                                        <Wallet size={24} className="text-brand" />
                                    </div>
                                </div>
                            </div>
                        </div>

                        {/* Received / Paid out pair with plain comparisons */}
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                            <Stat
                                label={`Money received · last 3 months`}
                                value={formatINR(cashflow.total_inflow)}
                                tone="good"
                                stamp="Aaya"
                                stampTone="good"
                                context={receivedLine ?? undefined}
                            />
                            <Stat
                                label={`Money paid out · last 3 months`}
                                value={formatINR(cashflow.total_outflow)}
                                tone="bad"
                                stamp="Gayaa"
                                stampTone="attention"
                                context={
                                    cashflow.total_inflow > 0
                                        ? `You kept ₹${Math.max(0, Math.round(cashflow.total_inflow - cashflow.total_outflow)).toLocaleString('en-IN')} of what came in.`
                                        : 'No income recorded in this period yet.'
                                }
                            />
                        </div>
                    </>
                ) : (
                    <EmptyState
                        icon={Wallet}
                        title="Your books are empty"
                        description="Add your first entry below — photograph a bill or record a payment — and your briefing will fill up."
                    />
                )}
            </div>

            {/* ===== CHART WITH A MESSAGE ===== */}
            {cashflow && monthly.length > 0 && (
                <div ref={chartRef} className="card p-6">
                    <div className="flex items-start justify-between mb-5 flex-wrap gap-3">
                        <div>
                            <h3 className="font-display text-xl font-semibold text-ink">
                                {chartHeadline ?? 'Money in and out'}
                            </h3>
                            <p className="hint-text mt-1">Month by month. Green above the line means you kept more than you spent.</p>
                        </div>
                        <div className="flex items-center gap-4 text-xs font-semibold">
                            <span className="flex items-center gap-1.5 text-ink-soft"><span className="w-2.5 h-2.5 rounded-full bg-brand" /> Coming in</span>
                            <span className="flex items-center gap-1.5 text-ink-soft"><span className="w-2.5 h-2.5 rounded-full bg-danger" /> Going out</span>
                        </div>
                    </div>

                    <div className="h-[280px] w-full">
                        {!mounted ? (
                            <div className="h-full w-full flex items-center justify-center text-ink-faint animate-pulse text-sm">Drawing the ledger…</div>
                        ) : (
                            <ResponsiveContainer width="100%" height={280} minWidth={0}>
                                <AreaChart data={monthly.map(m => ({ ...m, name: m.label }))} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                                    <defs>
                                        <linearGradient id="gIn" x1="0" y1="0" x2="0" y2="1">
                                            <stop offset="5%" stopColor="var(--brand)" stopOpacity={0.25} />
                                            <stop offset="95%" stopColor="var(--brand)" stopOpacity={0} />
                                        </linearGradient>
                                        <linearGradient id="gOut" x1="0" y1="0" x2="0" y2="1">
                                            <stop offset="5%" stopColor="var(--danger)" stopOpacity={0.22} />
                                            <stop offset="95%" stopColor="var(--danger)" stopOpacity={0} />
                                        </linearGradient>
                                    </defs>
                                    <CartesianGrid strokeDasharray="2 4" vertical={false} stroke="var(--rule)" />
                                    <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: 'var(--ink-faint)', fontSize: 12 }} dy={8} />
                                    <YAxis axisLine={false} tickLine={false} tick={{ fill: 'var(--ink-faint)', fontSize: 12 }}
                                           tickFormatter={(v) => v >= 100000 ? `₹${(v / 100000).toFixed(0)}L` : v >= 1000 ? `₹${(v / 1000).toFixed(0)}k` : `₹${v}`} />
                                    <Tooltip content={<FlowTooltip />} cursor={{ stroke: 'var(--rule-strong)', strokeWidth: 1, strokeDasharray: '4 4' }} />
                                    <Area type="monotone" dataKey="inflow" name="Coming in" stroke="var(--brand)" fill="url(#gIn)" strokeWidth={2.5} animationDuration={900} />
                                    <Area type="monotone" dataKey="outflow" name="Going out" stroke="var(--danger)" fill="url(#gOut)" strokeWidth={2.5} animationDuration={900} />
                                </AreaChart>
                            </ResponsiveContainer>
                        )}
                    </div>
                </div>
            )}

            {/* ===== FORECAST + INSIGHTS ===== */}
            <div ref={bottomRef} className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* What's next */}
                <div className="card p-6">
                    <div className="flex items-center gap-3 mb-4">
                        <span className="w-9 h-9 rounded-xl bg-haldi/10 text-haldi flex items-center justify-center">
                            <TrendingUp size={17} />
                        </span>
                        <div>
                            <h3 className="font-display text-xl font-semibold text-ink">What&apos;s coming next</h3>
                            <p className="hint-text">Verity&apos;s reading of the weeks ahead.</p>
                        </div>
                    </div>

                    {loading && !forecast ? (
                        <SkeletonCard lines={3} />
                    ) : forecast ? (
                        <div className="space-y-4">
                            <div className="flex items-center gap-2">
                                <span className="text-[11px] text-ink-faint font-bold uppercase tracking-wider">Direction</span>
                                <Stamp tone={forecast.trend === 'improving' ? 'good' : forecast.trend === 'declining' ? 'attention' : 'warn'}>
                                    {forecast.trend === 'improving' ? 'Improving' : forecast.trend === 'declining' ? 'Slowing down' : 'Steady'}
                                </Stamp>
                            </div>
                            <p className="text-ink-soft leading-relaxed text-[15px]">{forecast.summary}</p>
                            {(forecast.recommendations?.length ?? 0) > 0 && (
                                <div className="pt-1">
                                    <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint mb-2.5">Good moves to consider</p>
                                    <ul className="space-y-2.5">
                                        {forecast.recommendations.slice(0, 3).map((rec, i) => (
                                            <li key={i} className="flex items-start gap-3 text-sm text-ink-soft">
                                                <span className="flex-shrink-0 w-5 h-5 rounded-full bg-haldi/15 text-haldi text-[11px] font-bold flex items-center justify-center mt-0.5">{i + 1}</span>
                                                {rec}
                                            </li>
                                        ))}
                                    </ul>
                                </div>
                            )}
                        </div>
                    ) : (
                        <p className="text-sm text-ink-faint py-6 text-center italic">Add some entries to the books first.</p>
                    )}
                </div>

                {/* Insights preview */}
                <div>
                    <div className="flex items-center justify-between mb-4">
                        <SectionLabel>Things Verity noticed</SectionLabel>
                        <a href="/insights" className="text-sm font-semibold text-brand hover:text-brand-strong flex items-center gap-1 -ml-2">
                            See all <ArrowRight size={14} />
                        </a>
                    </div>
                    <div className="space-y-3">
                        {loading && insights.length === 0 ? (
                            <>
                                <SkeletonCard lines={2} />
                                <SkeletonCard lines={2} />
                            </>
                        ) : insights.length > 0 ? (
                            insights.slice(0, 3).map((insight, idx) => (
                                <div key={idx} className="card p-4 hover:shadow-md transition-shadow">
                                    <div className="flex items-start justify-between gap-4">
                                        <div className="flex-1 min-w-0">
                                            <div className="flex items-center gap-2 mb-1">
                                                <span className={`text-[10px] font-bold uppercase tracking-wider ${
                                                    insight.severity === 'high' ? 'text-danger' :
                                                    insight.severity === 'medium' ? 'text-haldi' : 'text-brand'
                                                }`}>
                                                    {SEVERITY_WORD[insight.severity] ?? insight.severity}
                                                </span>
                                            </div>
                                            <h4 className="text-sm font-semibold text-ink mb-1">{insight.title}</h4>
                                            <p className="text-xs text-ink-soft line-clamp-2 leading-relaxed">{insight.description}</p>
                                        </div>
                                    </div>
                                </div>
                            ))
                        ) : (
                            <div className="card border-dashed p-8 text-center">
                                <p className="text-sm text-ink-faint">No notes yet — keep adding entries and Verity will start noticing patterns.</p>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* ===== QUICK ACTIONS + INGESTION ===== */}
            <div>
                <SectionLabel>Add to your books</SectionLabel>
                <DataIngestion />
            </div>
        </div>
    );
}

/* Chart tooltip — human words, exact numbers. */
function FlowTooltip({ active, payload, label }: {
    active?: boolean;
    payload?: Array<{ payload?: { inflow?: number; outflow?: number } }>;
    label?: string;
}) {
    if (!active || !payload?.length) return null;
    const row = payload[0]?.payload ?? {};
    return (
        <div className="card px-4 py-3">
            <p className="text-xs font-bold uppercase tracking-wider text-ink-faint mb-2">{label}</p>
            <div className="space-y-1">
                <p className="text-xs font-semibold text-brand tnum flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-brand" /> Came in {formatINR(row.inflow ?? 0)}
                </p>
                <p className="text-xs font-semibold text-danger tnum flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-danger" /> Went out {formatINR(row.outflow ?? 0)}
                </p>
            </div>
        </div>
    );
}
