"use client";

import React, { useState, useEffect, useRef } from 'react';
import { API } from '../../lib/api';
import { Insight, normalizeInsights } from '../../types';
import gsap from 'gsap';
import { Lightbulb, AlertTriangle, CheckCircle2, Info, RefreshCw, ArrowRight } from 'lucide-react';
import { PageHeader, Stamp, GhostButton } from '../../components/ui';
import { useBusiness } from '../../lib/useBusiness';

export default function InsightsPage() {
    const { businessId, ready } = useBusiness();
    const [insights, setInsights] = useState<Insight[]>([]);
    const [loading, setLoading] = useState(false);
    const containerRef = useRef<HTMLDivElement>(null);

    const fetchInsights = async () => {
        if (businessId == null) return;
        setLoading(true);
        try {
            const res = await API.get(`/insights/${businessId}`);
            if (res.data && res.data.insights) {
                setInsights(normalizeInsights(res.data.insights));
            } else {
                setInsights([]);
            }
        } catch (error) {
            console.warn("Failed to load insights, utilizing mock data for demo.");
            setInsights([
                { type: "Risk", severity: "high", title: "Late Payment Trend", description: "Customer 'TechCorp' has delayed payments for 3 consecutive months. This is impacting your working capital cycle.", call_to_action: "Send Reminder" },
                { type: "Optimization", severity: "medium", title: "Recurring Expense Increase", description: "Software subscription costs have risen by 15% this quarter. Consider auditing unused seats.", call_to_action: "Review Subscriptions" },
                { type: "Opportunity", severity: "low", title: "Surplus Cash", description: "You have excess liquidity that could be invested in short-term liquid funds to earn 6-7% annual returns.", call_to_action: "View Options" },
                { type: "Compliance", severity: "medium", title: "GST Filing Due", description: "Upcoming GST filing deadline in 5 days. Ensure all invoices are reconciled.", call_to_action: "Reconcile Now" }
            ]);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (ready) fetchInsights();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [businessId, ready]);

    useEffect(() => {
        if (insights.length > 0 && containerRef.current) {
            const cards = gsap.utils.selector(containerRef.current)('.insight-card');
            gsap.fromTo(cards,
                { y: 20, opacity: 0 },
                { y: 0, opacity: 1, duration: 0.5, stagger: 0.08, ease: "power2.out", clearProps: "all" }
            );
        }
    }, [insights]);

    const severityConfig = (severity: string) => {
        switch (severity) {
            case 'high': return { stamp: 'red' as const, icon: AlertTriangle, label: 'Urgent' };
            case 'medium': return { stamp: 'amber' as const, icon: Info, label: 'Watch' };
            case 'low': return { stamp: 'green' as const, icon: CheckCircle2, label: 'Healthy' };
            default: return { stamp: 'ink' as const, icon: Lightbulb, label: 'Note' };
        }
    };

    return (
        <div>
            <PageHeader
                title="Business Intelligence"
                hindi="सूझ"
                subtitle="Your munshi's reading of the books — risks, opportunities, and what to do next."
            >
                <GhostButton onClick={fetchInsights} disabled={loading || businessId == null}>
                    <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </GhostButton>
            </PageHeader>

            <div ref={containerRef} className="space-y-4">
                {loading ? (
                    <div className="space-y-4">
                        {[1, 2, 3].map((i) => (
                            <div key={i} className="h-32 ledger-card animate-pulse" />
                        ))}
                    </div>
                ) : insights.length > 0 ? (
                    insights.map((insight, idx) => {
                        const cfg = severityConfig(insight.severity);
                        const Icon = cfg.icon;
                        return (
                            <div key={idx} className="insight-card ledger-card ledger-margin overflow-hidden">
                                <div className="pl-12 pr-6 py-6 flex flex-col md:flex-row gap-6">
                                    <div className="flex-1 space-y-3">
                                        <div className="flex flex-wrap items-center gap-3">
                                            <Stamp tone={cfg.stamp}>
                                                <Icon size={11} />
                                                {cfg.label}
                                            </Stamp>
                                            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint">
                                                {insight.type}
                                            </span>
                                        </div>
                                        <h3 className="font-display text-2xl font-semibold text-ink">
                                            {insight.title}
                                        </h3>
                                        <p className="text-ink-soft leading-relaxed text-[15px]">
                                            {insight.description}
                                        </p>
                                    </div>

                                    <div className="md:w-72 flex-shrink-0 flex flex-col justify-center border-t md:border-t-0 md:border-l border-rule pt-4 md:pt-0 md:pl-6">
                                        <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint mb-2">
                                            Munshi recommends
                                        </span>
                                        <div className="group p-3.5 rounded-lg bg-brand/5 border border-brand/20 text-sm text-brand font-semibold cursor-pointer hover:bg-brand/10 transition-colors flex items-center justify-between gap-2">
                                            {insight.call_to_action}
                                            <ArrowRight size={15} className="flex-shrink-0 group-hover:translate-x-0.5 transition-transform" />
                                        </div>
                                    </div>
                                </div>
                            </div>
                        );
                    })
                ) : (
                    <div className="text-center py-24 ledger-card border-dashed">
                        <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-haldi/10 mb-4">
                            <Lightbulb size={24} className="text-haldi" />
                        </div>
                        <h3 className="font-display text-xl font-semibold text-ink mb-1.5">No insights yet</h3>
                        <p className="text-sm text-ink-faint max-w-sm mx-auto">
                            Once your books have some entries, your munshi will start reading them for you.
                        </p>
                    </div>
                )}
            </div>
        </div>
    );
}
