"use client";

import React, { useState, useEffect, useRef } from 'react';
import gsap from 'gsap';
import { API } from '../../lib/api';
import { Insight, normalizeInsights } from '../../types';
import { Lightbulb, AlertTriangle, CheckCircle2, Info, RefreshCw, ArrowRight } from 'lucide-react';
import { PageHeader, Stamp, GhostButton, EmptyState, SkeletonCard, Alert } from '../../components/ui';
import { useBusiness } from '../../lib/useBusiness';

/* Insights = notes from your munshi. Written for a business owner, not an accountant. */

const SEVERITY: Record<string, { word: string; tone: 'attention' | 'warn' | 'good'; icon: React.ElementType; blurb: string }> = {
    high: { word: 'Needs attention', tone: 'attention', icon: AlertTriangle, blurb: 'Worth acting on soon' },
    medium: { word: 'Keep an eye', tone: 'warn', icon: Info, blurb: 'Not urgent — but don\u2019t ignore it' },
    low: { word: 'All good', tone: 'good', icon: CheckCircle2, blurb: 'Things are going well here' },
};

export default function InsightsPage() {
    const { businessId, ready } = useBusiness();
    const [insights, setInsights] = useState<Insight[] | null>(null);
    const [loading, setLoading] = useState(false);
    const containerRef = useRef<HTMLDivElement>(null);

    const fetchInsights = async () => {
        if (businessId == null) return;
        setLoading(true);
        try {
            const res = await API.get(`/insights/${businessId}`);
            setInsights(normalizeInsights(res.data?.insights ?? []));
        } catch {
            setInsights([]);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (ready && insights === null) void fetchInsights();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [businessId, ready]);

    useEffect(() => {
        if (insights && insights.length > 0 && containerRef.current) {
            const cards = gsapCards(containerRef.current);
            cards();
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [insights]);

    return (
        <div>
            <PageHeader
                title="What Verity Noticed"
                hindi="सूझ"
                subtitle="Your munshi reads your books and leaves notes here — what's going well, what needs watching, and what you might do next."
            >
                <GhostButton onClick={fetchInsights} disabled={loading || businessId == null}>
                    <RefreshCw size={15} className={loading ? 'animate-spin' : ''} />
                    Refresh
                </GhostButton>
            </PageHeader>

            <div className="mb-6">
                <Alert tone="info" icon={Lightbulb}>
                    <span className="font-medium text-ink">New here?</span> Each note below is written in plain
                    words — no accounting jargon. The coloured label tells you how urgently it matters.
                </Alert>
            </div>

            <div ref={containerRef} className="space-y-4">
                {!ready || (insights === null && loading) ? (
                    <>
                        <SkeletonCard lines={3} />
                        <SkeletonCard lines={3} />
                        <SkeletonCard lines={3} />
                    </>
                ) : insights && insights.length > 0 ? (
                    insights.map((insight, idx) => {
                        const cfg = SEVERITY[insight.severity] ?? SEVERITY.low;
                        const Icon = cfg.icon;
                        return (
                            <div key={idx} className="insight-card card ledger-margin overflow-hidden fade-up">
                                <div className="pl-12 pr-6 py-6 flex flex-col md:flex-row gap-6">
                                    <div className="flex-1 space-y-3 min-w-0">
                                        <div className="flex flex-wrap items-center gap-3">
                                            <Stamp tone={cfg.tone}>
                                                <Icon size={11} />
                                                {cfg.word}
                                            </Stamp>
                                            <span className="hint-text">{cfg.blurb}</span>
                                        </div>
                                        <h3 className="font-display text-xl sm:text-2xl font-semibold text-ink">
                                            {insight.title}
                                        </h3>
                                        <p className="text-ink-soft leading-relaxed text-[15px]">
                                            {insight.description}
                                        </p>
                                    </div>

                                    {insight.call_to_action && (
                                        <div className="md:w-64 flex-shrink-0 flex flex-col justify-center border-t md:border-t-0 md:border-l border-rule pt-4 md:pt-0 md:pl-6">
                                            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint mb-2">
                                                What you could do
                                            </span>
                                            <div className="group p-3.5 rounded-xl bg-brand/5 border border-brand/20 text-sm text-brand font-semibold hover:bg-brand/10 transition-colors flex items-center justify-between gap-2 cursor-pointer">
                                                {insight.call_to_action}
                                                <ArrowRight size={15} className="flex-shrink-0 group-hover:translate-x-0.5 transition-transform" />
                                            </div>
                                        </div>
                                    )}
                                </div>
                            </div>
                        );
                    })
                ) : (
                    <EmptyState
                        icon={Lightbulb}
                        title="No notes yet"
                        description="Once your books have some entries, Verity will start noticing patterns — slow payers, growing expenses, good weeks — and leave notes here."
                    />
                )}
            </div>
        </div>
    );
}

/* Subtle stagger entrance via GSAP, kept tiny. */
function gsapCards(container: HTMLElement) {
    const cards = gsap.utils.selector(container)('.insight-card');
    return () =>
        gsap.fromTo(cards,
            { y: 18, opacity: 0 },
            { y: 0, opacity: 1, duration: 0.45, stagger: 0.07, ease: "power2.out", clearProps: "all" });
}
