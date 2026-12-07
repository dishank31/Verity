"use client";

import React, { useState } from 'react';
import { API } from '../../lib/api';
import {
    Search, Globe, TrendingUp, AlertTriangle, FileText, ExternalLink,
    ChevronDown, ChevronUp, Target, Users, Lightbulb, Loader2
} from 'lucide-react';
import { PageHeader, Stamp, SectionLabel, PrimaryButton, GhostButton, EmptyState, Alert } from '../../components/ui';
import { useBusiness } from '../../lib/useBusiness';

interface MarketInsight {
    category: string;
    title: string;
    summary: string;
    relevance: string;
    source_url?: string;
    actionable_suggestion?: string;
}

interface ResearchReport {
    market_insights: MarketInsight[];
    industry_outlook?: string;
    key_competitors?: string[];
    recommended_actions?: string[];
    queries_used?: string[];
    sources_scraped?: number;
    scraping_errors?: string[];
}

const MOCK_REPORT: ResearchReport = {
    market_insights: [
        {
            category: "trend",
            title: "Digital Payment Adoption Surges in Tier-2 Cities",
            summary: "UPI transactions in tier-2 cities grew 45% YoY, with small merchants leading adoption. Businesses accepting digital payments report 30% faster receivables.",
            relevance: "high",
            source_url: "https://example.com/upi-growth",
            actionable_suggestion: "Enable UPI QR payments at all customer touchpoints to reduce collection delays."
        },
        {
            category: "opportunity",
            title: "Government PLI Scheme Extended to MSME Suppliers",
            summary: "The Production Linked Incentive scheme now covers MSME suppliers in the electronics value chain, offering 4-6% incentives on incremental sales.",
            relevance: "high",
            source_url: "https://example.com/pli-scheme",
            actionable_suggestion: "Check eligibility criteria and apply before the March deadline."
        },
        {
            category: "threat",
            title: "Rising Raw Material Costs Squeeze Margins",
            summary: "Steel and copper prices have risen 12% this quarter due to global supply constraints, impacting manufacturing MSMEs.",
            relevance: "medium",
            source_url: "https://example.com/commodity-prices",
            actionable_suggestion: "Consider forward contracts or bulk purchasing to lock in current prices."
        },
        {
            category: "scheme",
            title: "CGTMSE Credit Guarantee Limit Raised to ₹5 Crore",
            summary: "The credit guarantee scheme for MSMEs now covers loans up to ₹5 crore without collateral, easing working capital access.",
            relevance: "high",
            actionable_suggestion: "Approach your bank to restructure existing loans under the enhanced guarantee."
        },
        {
            category: "regulation",
            title: "E-Invoicing Threshold Lowered to ₹5 Crore Turnover",
            summary: "Businesses with turnover above ₹5 crore must now generate e-invoices for B2B transactions from August 2024.",
            relevance: "medium",
            source_url: "https://example.com/e-invoice",
            actionable_suggestion: "Upgrade your billing software to support IRN generation before the deadline."
        }
    ],
    industry_outlook: "The MSME sector is projected to grow 8.5% in FY25, driven by digital adoption and export incentives. However, input cost inflation and delayed receivables remain key headwinds. Businesses that digitize collections and diversify supplier bases are best positioned.",
    key_competitors: ["Khatabook", "OkCredit", "Vyapar", "myBillBook"],
    recommended_actions: [
        "Digitize receivables tracking to reduce average collection period below 45 days",
        "Apply for CGTMSE-backed working capital loan to fund inventory expansion",
        "Register on GeM portal to access government procurement opportunities",
        "Implement e-invoicing compliance ahead of the August deadline"
    ],
    queries_used: ["MSME digital payment trends 2024", "PLI scheme MSME eligibility", "CGTMSE credit guarantee limit", "e-invoicing threshold India"],
    sources_scraped: 12,
    scraping_errors: []
};

const CATEGORY_CONFIG: Record<string, { label: string; stamp: 'info' | 'good' | 'attention' | 'warn' | 'neutral'; icon: React.ElementType }> = {
    trend: { label: 'Trend', stamp: 'info', icon: TrendingUp },
    opportunity: { label: 'Opportunity', stamp: 'good', icon: Target },
    threat: { label: 'Warning', stamp: 'attention', icon: AlertTriangle },
    regulation: { label: 'New Rule', stamp: 'warn', icon: FileText },
    scheme: { label: 'Scheme', stamp: 'neutral', icon: Lightbulb },
};

const RELEVANCE_CONFIG: Record<string, { label: string; cls: string }> = {
    high: { label: 'Very relevant', cls: 'text-ink font-bold' },
    medium: { label: 'Worth a look', cls: 'text-haldi' },
    low: { label: 'Might help', cls: 'text-ink-faint' },
};

export default function ResearchPage() {
    const { businessId } = useBusiness();
    const [report, setReport] = useState<ResearchReport | null>(null);
    const [isDemoPreview, setIsDemoPreview] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [activeFilter, setActiveFilter] = useState<string>('all');
    const [showQueries, setShowQueries] = useState(false);

    const runResearch = async () => {
        if (businessId == null) return;
        setLoading(true);
        setError(null);
        setIsDemoPreview(false);
        try {
            const res = await API.get(`/research/${businessId}`, { timeout: 120000 });
            if (res.data) {
                setReport(res.data);
            } else {
                setError('Market research returned no data. Please try again.');
            }
        } catch (err: unknown) {
            const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
            setError(typeof detail === 'string' ? detail : 'Market research service is currently unavailable.');
            setReport(null);
        } finally {
            setLoading(false);
        }
    };

    const loadDemoPreview = () => {
        setError(null);
        setIsDemoPreview(true);
        setReport(MOCK_REPORT);
    };

    const filteredInsights = report?.market_insights.filter(
        (i) => activeFilter === 'all' || i.category === activeFilter
    ) ?? [];

    const categories = ['all', ...Object.keys(CATEGORY_CONFIG)];

    return (
        <div>
            <PageHeader
                title="Market News"
                hindi="बाज़ार"
                subtitle="What's happening outside your shop that could help or hurt your business — trends, government schemes, and warnings, in plain words."
            >
                <PrimaryButton onClick={runResearch} disabled={loading || businessId == null}>
                    {loading ? <Loader2 size={15} className="animate-spin" /> : <Search size={15} />}
                    {loading ? 'Scanning…' : 'Check the market'}
                </PrimaryButton>
            </PageHeader>

            {error && (
                <div className="mb-6">
                    <Alert tone="danger" title="Market research unavailable" icon={AlertTriangle}>
                        <div className="flex flex-wrap items-center justify-between gap-3 mt-1">
                            <span>{error}</span>
                            <GhostButton onClick={loadDemoPreview} className="!py-1.5 !px-3 text-xs">
                                Preview sample report
                            </GhostButton>
                        </div>
                    </Alert>
                </div>
            )}

            {isDemoPreview && (
                <div className="mb-6">
                    <Alert tone="warning" title="Sample preview only">
                        Showing sample demo market report — not live research for your business.
                    </Alert>
                </div>
            )}

            {loading && (
                <div className="card p-16 text-center fade-up">
                    <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-neel/10 mb-5 relative">
                        <Globe size={28} className="text-neel animate-pulse" />
                        <div className="absolute inset-0 rounded-full border-2 border-neel/30 border-t-neel animate-spin" />
                    </div>
                    <h3 className="font-display text-xl font-semibold text-ink mb-2">Scanning the bazaar…</h3>
                    <p className="text-sm text-ink-faint max-w-md mx-auto">
                        Reading industry news, government schemes, and market signals. This can take up to two minutes.
                    </p>
                </div>
            )}

            {!loading && !report && (
                <EmptyState
                    icon={Search}
                    title="No market news yet"
                    description="Run a scan and Verity will look for trends, schemes and risks that matter to a business like yours."
                    action={<PrimaryButton onClick={runResearch}><Search size={15} /> Check the market</PrimaryButton>}
                />
            )}

            {!loading && report && (
                <div className="space-y-8">
                    {/* Meta row */}
                    <div className="flex flex-wrap items-center gap-3 text-xs text-ink-faint">
                        <span className="flex items-center gap-1.5">
                            <Globe size={13} />
                            {report.sources_scraped ?? 0} sources scanned
                        </span>
                        <span className="text-rule-strong">•</span>
                        <span>{report.market_insights.length} insights found</span>
                        {report.queries_used && report.queries_used.length > 0 && (
                            <>
                                <span className="text-rule-strong">•</span>
                                <button
                                    onClick={() => setShowQueries(!showQueries)}
                                    className="flex items-center gap-1 text-neel hover:underline font-medium"
                                >
                                    {showQueries ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                                    {report.queries_used.length} queries used
                                </button>
                            </>
                        )}
                    </div>

                    {showQueries && report.queries_used && (
                        <div className="ledger-card p-4">
                            <div className="flex flex-wrap gap-2">
                                {report.queries_used.map((q, i) => (
                                    <span key={i} className="px-3 py-1.5 rounded-full bg-paper-2 border border-rule text-xs text-ink-soft font-medium">
                                        &ldquo;{q}&rdquo;
                                    </span>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Industry outlook */}
                    {report.industry_outlook && (
                        <div className="ledger-card ledger-margin p-6 pl-12">
                            <SectionLabel>Industry Outlook</SectionLabel>
                            <p className="text-ink-soft leading-relaxed text-[15px] mt-2">
                                {report.industry_outlook}
                            </p>
                        </div>
                    )}

                    {/* Category filters */}
                    <div className="flex flex-wrap gap-2">
                        {categories.map((cat) => {
                            const isActive = activeFilter === cat;
                            const cfg = cat !== 'all' ? CATEGORY_CONFIG[cat] : null;
                            return (
                                <button
                                    key={cat}
                                    onClick={() => setActiveFilter(cat)}
                                    className={`px-4 py-2 rounded-full text-xs font-bold uppercase tracking-wider transition-all border ${
                                        isActive
                                            ? 'bg-ink text-paper border-ink'
                                            : 'bg-card text-ink-soft border-rule hover:border-rule-strong'
                                    }`}
                                >
                                    {cfg ? cfg.label : 'All'}
                                </button>
                            );
                        })}
                    </div>

                    {/* Insight cards */}
                    <div className="space-y-4">
                        {filteredInsights.map((insight, idx) => {
                            const catCfg = CATEGORY_CONFIG[insight.category] ?? CATEGORY_CONFIG.trend;
                            const relCfg = RELEVANCE_CONFIG[insight.relevance] ?? RELEVANCE_CONFIG.medium;
                            const CatIcon = catCfg.icon;
                            return (
                                <div key={idx} className="ledger-card overflow-hidden">
                                    <div className="p-6">
                                        <div className="flex flex-wrap items-center gap-3 mb-3">
                                            <Stamp tone={catCfg.stamp}>
                                                <CatIcon size={11} />
                                                {catCfg.label}
                                            </Stamp>
                                            <span className={`text-[11px] font-bold uppercase tracking-[0.14em] ${relCfg.cls}`}>
                                                {relCfg.label}
                                            </span>
                                        </div>
                                        <h3 className="font-display text-xl font-semibold text-ink mb-2">
                                            {insight.title}
                                        </h3>
                                        <p className="text-ink-soft leading-relaxed text-[15px] mb-4">
                                            {insight.summary}
                                        </p>

                                        {insight.actionable_suggestion && (
                                            <div className="p-3.5 rounded-lg bg-mehndi/5 border border-mehndi/20 text-sm text-mehndi font-medium flex items-start gap-2.5">
                                                <Target size={15} className="flex-shrink-0 mt-0.5" />
                                                {insight.actionable_suggestion}
                                            </div>
                                        )}

                                        {insight.source_url && (
                                            <a
                                                href={insight.source_url}
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                className="inline-flex items-center gap-1.5 mt-4 text-xs font-semibold text-neel hover:underline"
                                            >
                                                <ExternalLink size={12} />
                                                View source
                                            </a>
                                        )}
                                    </div>
                                </div>
                            );
                        })}
                    </div>

                    {/* Actions + Competitors grid */}
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                        {report.recommended_actions && report.recommended_actions.length > 0 && (
                            <div className="ledger-card p-6">
                                <SectionLabel>Recommended Actions</SectionLabel>
                                <ol className="mt-4 space-y-3">
                                    {report.recommended_actions.map((action, i) => (
                                        <li key={i} className="flex gap-3 text-sm text-ink-soft leading-relaxed">
                                            <span className="flex-shrink-0 w-6 h-6 rounded-full bg-brand/10 text-brand text-xs font-bold flex items-center justify-center">
                                                {i + 1}
                                            </span>
                                            {action}
                                        </li>
                                    ))}
                                </ol>
                            </div>
                        )}

                        {report.key_competitors && report.key_competitors.length > 0 && (
                            <div className="ledger-card p-6">
                                <SectionLabel>Key Competitors</SectionLabel>
                                <div className="mt-4 flex flex-wrap gap-2">
                                    {report.key_competitors.map((comp, i) => (
                                        <span key={i} className="px-4 py-2 rounded-lg bg-paper-2 border border-rule text-sm font-semibold text-ink flex items-center gap-2">
                                            <Users size={14} className="text-ink-faint" />
                                            {comp}
                                        </span>
                                    ))}
                                </div>
                            </div>
                        )}
                    </div>
                </div>
            )}
        </div>
    );
}
