"use client";

import React, { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { API } from '../lib/api';
import { CashflowSummary, Insight, ForecastResponse, normalizeInsights } from '../types';
import {
    TrendingUp, TrendingDown, ArrowRight, Wallet, ArrowDownToLine, ArrowUpFromLine,
    RefreshCw, Sparkles, Minus
} from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import DataIngestion from '../components/DataIngestion';
import { PageHeader, SectionLabel, Stamp, formatINR, GhostButton } from '../components/ui';
import { useAuth } from '../lib/auth';
import { useRouter } from 'next/navigation';

// Mock data for the chart
const chartData = [
    { month: 'Jan', inflow: 420000, outflow: 380000 },
    { month: 'Feb', inflow: 380000, outflow: 390000 },
    { month: 'Mar', inflow: 550000, outflow: 410000 },
    { month: 'Apr', inflow: 480000, outflow: 350000 },
    { month: 'May', inflow: 510000, outflow: 460000 },
    { month: 'Jun', inflow: 640000, outflow: 430000 },
];

const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
        return (
            <div className="ledger-card px-4 py-3">
                <p className="text-xs font-bold uppercase tracking-wider text-ink-faint mb-2">{label}</p>
                <div className="space-y-1">
                    <p className="text-xs font-semibold text-mehndi flex items-center gap-2 tnum">
                        <span className="w-2 h-2 rounded-full bg-mehndi" />
                        Inflow {formatINR(payload[0].value)}
                    </p>
                    <p className="text-xs font-semibold text-brand flex items-center gap-2 tnum">
                        <span className="w-2 h-2 rounded-full bg-brand" />
                        Outflow {formatINR(payload[1].value)}
                    </p>
                </div>
            </div>
        );
    }
    return null;
};

export default function DashboardPage() {
    const router = useRouter();
    const { user, business, loading: authLoading, isAuthenticated } = useAuth();
    const businessId = business?.id ?? null;
    const [loading, setLoading] = useState(false);
    const [mounted, setMounted] = useState(false);
    const [todayLabel, setTodayLabel] = useState('');

    useEffect(() => {
        setMounted(true);
        setTodayLabel(new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' }));
    }, []);

    // Auth guard: send unauthenticated users to login (like a real deployed site).
    useEffect(() => {
        if (!authLoading && !isAuthenticated) {
            router.replace('/login');
        }
    }, [authLoading, isAuthenticated, router]);

    const [cashflow, setCashflow] = useState<CashflowSummary | null>(null);
    const [insights, setInsights] = useState<Insight[]>([]);
    const [forecast, setForecast] = useState<ForecastResponse | null>(null);

    const heroRef = useRef<HTMLDivElement>(null);
    const metricsRef = useRef<HTMLDivElement>(null);
    const chartRef = useRef<HTMLDivElement>(null);
    const bottomRef = useRef<HTMLDivElement>(null);

    const loadData = async () => {
        if (businessId == null) return;
        setLoading(true);
        try {
            const [cfRes, insRes, fcRes] = await Promise.allSettled([
                API.get(`/cashflow/summary/${businessId}`),
                API.get(`/insights/${businessId}`),
                API.get(`/forecast/${businessId}`)
            ]);

            if (cfRes.status === 'fulfilled') {
                setCashflow(cfRes.value.data);
            } else {
                setCashflow({ total_inflow: 1250000, total_outflow: 850000, net_balance: 400000 });
            }

            if (insRes.status === 'fulfilled') {
                setInsights(normalizeInsights(insRes.value.data.insights));
            } else {
                setInsights([
                    { type: "Risk", severity: "high", title: "Late Payment Trend", description: "Customer 'TechCorp' has delayed payments for 3 consecutive months.", call_to_action: "Send Reminder" },
                    { type: "Optimization", severity: "medium", title: "Recurring Expense Increase", description: "Software subscription costs have risen by 15% this quarter.", call_to_action: "Review Subscriptions" },
                    { type: "Opportunity", severity: "low", title: "Surplus Cash", description: "You have excess liquidity that could be invested in short-term liquid funds.", call_to_action: "View Options" }
                ]);
            }

            if (fcRes.status === 'fulfilled') {
                setForecast(fcRes.value.data);
            } else {
                setForecast({
                    summary: "Cashflow is projected to remain healthy for the next quarter, driven by seasonal sales uptake.",
                    trend: "improving",
                    recommendations: ["Stock up inventory for upcoming festival season", "Negotiate early payment discounts with top vendors"]
                });
            }
        } catch (error) {
            console.error("Error loading dashboard data", error);
        } finally {
            setLoading(false);
        }
    };

    // Run entrance animations once on mount.
    useEffect(() => {
        const tl = gsap.timeline({ defaults: { ease: "power2.out" } });
        if (heroRef.current) tl.fromTo(heroRef.current.children, { y: 24, opacity: 0 }, { y: 0, opacity: 1, duration: 0.7, stagger: 0.08 });
        if (metricsRef.current) tl.fromTo(metricsRef.current.children, { y: 18, opacity: 0 }, { y: 0, opacity: 1, duration: 0.55, stagger: 0.08 }, "-=0.35");
        if (chartRef.current) tl.fromTo(chartRef.current, { y: 18, opacity: 0 }, { y: 0, opacity: 1, duration: 0.55 }, "-=0.25");
        if (bottomRef.current) tl.fromTo(bottomRef.current.children, { y: 18, opacity: 0 }, { y: 0, opacity: 1, duration: 0.55, stagger: 0.08 }, "-=0.2");
    }, []);

    // Load data whenever the authenticated business is known.
    useEffect(() => {
        if (businessId != null) loadData();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [businessId]);

    const trendConfig = (trend?: string) => {
        if (trend === 'improving') return { icon: TrendingUp, cls: 'text-mehndi', label: 'Improving' };
        if (trend === 'declining') return { icon: TrendingDown, cls: 'text-brand', label: 'Declining' };
        return { icon: Minus, cls: 'text-haldi', label: 'Stable' };
    };
    const fc = trendConfig(forecast?.trend);
    const TrendIcon = fc.icon;

    // While checking auth (or redirecting), render nothing to avoid flashing the dashboard.
    if (authLoading || !isAuthenticated) {
        return (
            <div className="min-h-[50vh] flex items-center justify-center">
                <RefreshCw size={22} className="animate-spin text-ink-faint" />
            </div>
        );
    }

    return (
        <div className="space-y-10">
            {/* ===== HERO — the signature moment ===== */}
            <div ref={heroRef}>
                <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
                    <div>
                        <div className="flex items-center gap-3 mb-2">
                            <Stamp tone="red">Munshi's Note</Stamp>
                            {mounted && <span className="text-xs text-ink-faint">{todayLabel}</span>}
                        </div>
                        <h1 className="font-display text-4xl sm:text-5xl font-semibold tracking-tight text-ink leading-[1.05]">
                            Namaste, <span className="italic text-brand">{business?.owner_name?.split(' ')[0] || business?.name || 'there'}.</span>
                        </h1>
                        <p className="text-ink-soft mt-3 max-w-xl text-[15px] leading-relaxed">
                            Your ledger is balanced and your cash is being watched. Here's what your
                            munshi found in the books today.
                        </p>
                    </div>
                    <div className="flex items-center gap-3 flex-shrink-0">
                        <GhostButton onClick={loadData} disabled={loading || businessId == null}>
                            <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
                            {loading ? 'Refreshing' : 'Refresh'}
                        </GhostButton>
                    </div>
                </div>
                <div className="tear-line mt-6" />
            </div>

            {/* ===== THE ONE NUMBER ===== */}
            <div className="ledger-card ledger-margin relative overflow-hidden">
                <div className="pl-12 pr-6 py-7 sm:py-8 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
                    <div>
                        <p className="text-[11px] font-bold uppercase tracking-[0.18em] text-ink-faint mb-2">
                            Net Cash Position
                        </p>
                        <div className="flex items-baseline gap-3 flex-wrap">
                            <span className="font-display text-5xl sm:text-6xl font-semibold tracking-tight text-ink tnum">
                                {cashflow ? formatINR(cashflow.net_balance) : '₹ —'}
                            </span>
                            {forecast && (
                                <span className={`inline-flex items-center gap-1.5 text-sm font-semibold ${fc.cls}`}>
                                    <TrendIcon size={16} />
                                    {fc.label}
                                </span>
                            )}
                        </div>
                        <p className="text-sm text-ink-soft mt-2">
                            {forecast ? forecast.summary : 'Load data to see your cash position.'}
                        </p>
                    </div>
                    <div className="flex-shrink-0 self-start sm:self-center">
                        <div className="w-16 h-16 rounded-full border-2 border-mehndi/40 bg-mehndi/10 flex items-center justify-center rotate-[-4deg]">
                            <Wallet size={26} className="text-mehndi" />
                        </div>
                    </div>
                </div>
            </div>

            {/* ===== INFLOW / OUTFLOW ===== */}
            <div ref={metricsRef} className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                <div className="ledger-card p-6 flex items-start justify-between">
                    <div>
                        <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink-faint mb-1.5">Total Inflow</p>
                        <h3 className="font-display text-3xl font-semibold text-mehndi tnum">
                            {cashflow ? formatINR(cashflow.total_inflow) : '₹ —'}
                        </h3>
                        <p className="text-xs text-ink-faint mt-2 flex items-center gap-1.5">
                            <ArrowDownToLine size={13} className="text-mehndi" /> Money coming in
                        </p>
                    </div>
                    <Stamp tone="green">Jama</Stamp>
                </div>

                <div className="ledger-card p-6 flex items-start justify-between">
                    <div>
                        <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink-faint mb-1.5">Total Outflow</p>
                        <h3 className="font-display text-3xl font-semibold text-brand tnum">
                            {cashflow ? formatINR(cashflow.total_outflow) : '₹ —'}
                        </h3>
                        <p className="text-xs text-ink-faint mt-2 flex items-center gap-1.5">
                            <ArrowUpFromLine size={13} className="text-brand" /> Money going out
                        </p>
                    </div>
                    <Stamp tone="red">Kharcha</Stamp>
                </div>
            </div>

            {/* ===== CASHFLOW CHART ===== */}
            <div ref={chartRef} className="ledger-card p-6">
                <div className="flex items-center justify-between mb-6 flex-wrap gap-3">
                    <div className="flex items-center gap-3">
                        <span className="w-9 h-9 rounded-lg bg-neel/10 text-neel flex items-center justify-center">
                            <TrendingUp size={18} />
                        </span>
                        <div>
                            <h3 className="font-display text-xl font-semibold text-ink">Cashflow Trend</h3>
                            <p className="text-xs text-ink-faint">Inflow vs outflow, month by month</p>
                        </div>
                    </div>
                    <div className="flex items-center gap-4 text-xs font-semibold">
                        <span className="flex items-center gap-1.5 text-ink-soft"><span className="w-2.5 h-2.5 rounded-full bg-mehndi" /> Inflow</span>
                        <span className="flex items-center gap-1.5 text-ink-soft"><span className="w-2.5 h-2.5 rounded-full bg-brand" /> Outflow</span>
                    </div>
                </div>

                <div className="h-[300px] w-full">
                    {!mounted ? (
                        <div className="h-full w-full flex items-center justify-center text-ink-faint animate-pulse text-sm">Drawing the ledger…</div>
                    ) : (
                        <ResponsiveContainer width="100%" height={300} minWidth={0}>
                            <AreaChart data={chartData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                                <defs>
                                    <linearGradient id="colorInflow" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor="#3f7a4e" stopOpacity={0.28} />
                                        <stop offset="95%" stopColor="#3f7a4e" stopOpacity={0} />
                                    </linearGradient>
                                    <linearGradient id="colorOutflow" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="5%" stopColor="#b23a2f" stopOpacity={0.28} />
                                        <stop offset="95%" stopColor="#b23a2f" stopOpacity={0} />
                                    </linearGradient>
                                </defs>
                                <CartesianGrid strokeDasharray="2 4" vertical={false} stroke="var(--rule)" />
                                <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fill: 'var(--ink-faint)', fontSize: 12 }} dy={10} />
                                <YAxis axisLine={false} tickLine={false} tick={{ fill: 'var(--ink-faint)', fontSize: 12 }} tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`} />
                                <Tooltip content={<CustomTooltip />} cursor={{ stroke: 'var(--rule-strong)', strokeWidth: 1, strokeDasharray: '4 4' }} />
                                <Area type="monotone" dataKey="inflow" stroke="#3f7a4e" fillOpacity={1} fill="url(#colorInflow)" strokeWidth={2.5} animationDuration={1400} />
                                <Area type="monotone" dataKey="outflow" stroke="#b23a2f" fillOpacity={1} fill="url(#colorOutflow)" strokeWidth={2.5} animationDuration={1400} />
                            </AreaChart>
                        </ResponsiveContainer>
                    )}
                </div>
            </div>

            {/* ===== FORECAST + INSIGHTS ===== */}
            <div ref={bottomRef} className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Forecast */}
                <div className="ledger-card p-6">
                    <div className="flex items-center gap-3 mb-5">
                        <span className="w-9 h-9 rounded-lg bg-haldi/10 text-haldi flex items-center justify-center">
                            <Sparkles size={18} />
                        </span>
                        <div>
                            <h3 className="font-display text-xl font-semibold text-ink">Munshi's Forecast</h3>
                            <p className="text-xs text-ink-faint">What the next quarter looks like</p>
                        </div>
                    </div>

                    {forecast ? (
                        <div className="space-y-4">
                            <div className="flex items-center gap-2">
                                <span className="text-xs text-ink-faint font-semibold uppercase tracking-wider">Trend</span>
                                <Stamp tone={forecast.trend === 'improving' ? 'green' : forecast.trend === 'declining' ? 'red' : 'amber'}>
                                    {forecast.trend}
                                </Stamp>
                            </div>
                            <p className="text-ink-soft leading-relaxed text-[15px]">{forecast.summary}</p>
                            <div className="pt-2">
                                <h4 className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink-faint mb-2.5">Recommended moves</h4>
                                <ul className="space-y-2.5">
                                    {(forecast.recommendations || []).map((rec, i) => (
                                        <li key={i} className="flex items-start gap-3 text-sm text-ink-soft">
                                            <span className="flex-shrink-0 w-5 h-5 rounded-full bg-haldi/15 text-haldi text-[11px] font-bold flex items-center justify-center mt-0.5">{i + 1}</span>
                                            {rec}
                                        </li>
                                    ))}
                                </ul>
                            </div>
                        </div>
                    ) : (
                        <div className="text-center py-10 text-ink-faint italic text-sm">Load data to see the forecast</div>
                    )}
                </div>

                {/* Insights preview */}
                <div>
                    <div className="flex items-center justify-between mb-4">
                        <SectionLabel>Recent Insights</SectionLabel>
                        <a href="/insights" className="text-sm font-semibold text-brand hover:text-brand-deep flex items-center gap-1 transition-colors -mt-4">
                            View all <ArrowRight size={14} />
                        </a>
                    </div>
                    <div className="space-y-3">
                        {insights.length > 0 ? (
                            insights.slice(0, 3).map((insight, idx) => (
                                <div key={idx} className="ledger-card p-4 hover:shadow-md transition-shadow">
                                    <div className="flex items-start justify-between gap-4">
                                        <div className="flex-1 min-w-0">
                                            <div className="flex items-center gap-2 mb-1">
                                                <span className="text-[10px] font-bold uppercase tracking-wider text-ink-faint">{insight.type}</span>
                                            </div>
                                            <h4 className="text-sm font-semibold text-ink mb-1">{insight.title}</h4>
                                            <p className="text-xs text-ink-soft line-clamp-2 leading-relaxed">{insight.description}</p>
                                        </div>
                                        <span className={`flex-shrink-0 w-2.5 h-2.5 rounded-full mt-1 ${
                                            insight.severity === 'high' ? 'bg-brand' :
                                            insight.severity === 'medium' ? 'bg-haldi' : 'bg-mehndi'
                                        }`} />
                                    </div>
                                </div>
                            ))
                        ) : (
                            <div className="text-center py-10 text-ink-faint italic text-sm rounded-xl border border-dashed border-rule">
                                No insights yet
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* ===== DATA INGESTION ===== */}
            <div>
                <SectionLabel>Add to the books</SectionLabel>
                <DataIngestion />
            </div>
        </div>
    );
}
