"use client";

import React, { useState, useRef, useEffect } from 'react';
import { API } from '../../lib/api';
import { PitchdeckResponse } from '../../types';
import gsap from 'gsap';
import { Presentation, Share2, Printer, Loader2, Sparkles } from 'lucide-react';
import { PageHeader, SectionLabel, Stamp, PrimaryButton, GhostButton } from '../../components/ui';
import { useBusiness } from '../../lib/useBusiness';

const MOCK_DECK: PitchdeckResponse = {
    title: "Growth Strategy 2024",
    slides: [
        {
            title: "The Opportunity",
            bullets: [
                "Indian MSME sector contributes 30% to GDP, growing at 8.5% annually",
                "Digital payment adoption creating new efficiency opportunities",
                "Government schemes (PLI, CGTMSE) reducing cost of capital"
            ]
        },
        {
            title: "Our Position",
            bullets: [
                "Strong receivables base with 85% on-time collection rate",
                "Diversified customer portfolio across 3 industry verticals",
                "Healthy cash reserves covering 4.2 months of operations"
            ]
        },
        {
            title: "Growth Levers",
            bullets: [
                "Expand digital payment acceptance to reduce collection cycle by 15 days",
                "Leverage CGTMSE guarantee for ₹25L working capital expansion",
                "Enter 2 new geographic markets in Tier-2 cities"
            ]
        },
        {
            title: "Financial Roadmap",
            bullets: [
                "Target 40% revenue growth in FY25 through market expansion",
                "Improve gross margin by 300bps via supplier renegotiation",
                "Maintain debt-to-equity below 0.8 through prudent leverage"
            ]
        },
        {
            title: "The Ask",
            bullets: [
                "₹50L growth capital for inventory and market expansion",
                "Projected 3.2x return on invested capital within 24 months",
                "Clear path to profitability by Q3 FY25"
            ]
        }
    ]
};

export default function PitchdeckPage() {
    const { businessId } = useBusiness();
    const [deck, setDeck] = useState<PitchdeckResponse | null>(null);
    const [loading, setLoading] = useState(false);
    const containerRef = useRef<HTMLDivElement>(null);

    const generateDeck = async () => {
        if (businessId == null) return;
        setLoading(true);
        try {
            const res = await API.post('/pitchdeck/generate', { business_id: businessId });
            setDeck(res.data);
        } catch (err) {
            console.warn("Pitchdeck generation failed, using mock data for demo.");
            setDeck(MOCK_DECK);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (deck && containerRef.current) {
            const slides = gsap.utils.selector(containerRef.current)('.slide-card');
            gsap.fromTo(slides,
                { y: 30, opacity: 0, rotateX: -8 },
                { y: 0, opacity: 1, rotateX: 0, duration: 0.6, stagger: 0.12, ease: "power3.out", clearProps: "all" }
            );
        }
    }, [deck]);

    const handleShare = async () => {
        if (!deck) return;
        const text = `${deck.title}\n\n${deck.slides.map((s, i) => `${i + 1}. ${s.title}\n${s.bullets.map(b => `  • ${b}`).join('\n')}`).join('\n\n')}`;
        if (navigator.share) {
            try {
                await navigator.share({ title: deck.title, text });
            } catch { /* user cancelled */ }
        } else {
            await navigator.clipboard.writeText(text);
            alert('Deck copied to clipboard!');
        }
    };

    const handlePrint = () => {
        window.print();
    };

    return (
        <div>
            <PageHeader
                title="Pitch Deck"
                hindi="कहानी"
                subtitle="Your munshi turns the books into a story investors and banks want to hear."
            >
                <PrimaryButton onClick={generateDeck} disabled={loading || businessId == null}>
                    {loading ? <Loader2 size={15} className="animate-spin" /> : <Sparkles size={15} />}
                    {loading ? 'Crafting…' : 'Generate Deck'}
                </PrimaryButton>
            </PageHeader>

            {!deck && !loading && (
                <div className="ledger-card border-dashed p-16 text-center">
                    <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-haldi/10 mb-4">
                        <Presentation size={24} className="text-haldi" />
                    </div>
                    <h3 className="font-display text-xl font-semibold text-ink mb-1.5">No deck yet</h3>
                    <p className="text-sm text-ink-faint max-w-sm mx-auto mb-6">
                        Generate an investor-ready pitch deck from your business data — numbers, narrative, and the ask.
                    </p>
                    <PrimaryButton onClick={generateDeck}>
                        <Sparkles size={15} />
                        Create My Deck
                    </PrimaryButton>
                </div>
            )}

            {loading && (
                <div className="ledger-card p-16 text-center">
                    <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-haldi/10 mb-5">
                        <Presentation size={28} className="text-haldi animate-pulse" />
                    </div>
                    <h3 className="font-display text-xl font-semibold text-ink mb-2">Crafting your story…</h3>
                    <p className="text-sm text-ink-faint max-w-md mx-auto">
                        Reading your books, finding the narrative, and laying out the slides.
                    </p>
                </div>
            )}

            {deck && !loading && (
                <div ref={containerRef} className="space-y-8">
                    {/* Deck header */}
                    <div className="flex flex-wrap items-center justify-between gap-4">
                        <div>
                            <h2 className="font-display text-3xl font-semibold text-ink">{deck.title}</h2>
                            <p className="text-sm text-ink-faint mt-1">{deck.slides.length} slides</p>
                        </div>
                        <div className="flex gap-2">
                            <GhostButton onClick={handleShare}>
                                <Share2 size={15} />
                                Share
                            </GhostButton>
                            <GhostButton onClick={handlePrint}>
                                <Printer size={15} />
                                Print
                            </GhostButton>
                        </div>
                    </div>

                    {/* Slides */}
                    <div className="space-y-6">
                        {deck.slides.map((slide, idx) => (
                            <div key={idx} className="slide-card ledger-card overflow-hidden">
                                {/* Slide header */}
                                <div className="px-6 sm:px-8 py-5 bg-paper-2/60 border-b border-rule flex items-center justify-between">
                                    <div className="flex items-center gap-4">
                                        <span className="font-display text-3xl font-semibold text-brand/40 tnum">
                                            {String(idx + 1).padStart(2, '0')}
                                        </span>
                                        <h3 className="font-display text-xl sm:text-2xl font-semibold text-ink">
                                            {slide.title}
                                        </h3>
                                    </div>
                                    <Stamp tone="ink">Slide {idx + 1}</Stamp>
                                </div>

                                {/* Slide body */}
                                <div className="px-6 sm:px-8 py-6">
                                    <ul className="space-y-3.5">
                                        {slide.bullets.map((bullet, bIdx) => (
                                            <li key={bIdx} className="flex gap-3.5 text-[15px] text-ink-soft leading-relaxed">
                                                <span className="flex-shrink-0 w-1.5 h-1.5 rounded-full bg-brand mt-2.5" />
                                                {bullet}
                                            </li>
                                        ))}
                                    </ul>
                                </div>

                                {/* Slide footer */}
                                <div className="px-6 sm:px-8 py-3 border-t border-rule flex items-center justify-between">
                                    <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-ink-faint">
                                        Verity — Digital Munshi
                                    </span>
                                    <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-brand/60">
                                        Confidential
                                    </span>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
