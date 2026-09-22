"use client";

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import {
    BookOpen, ArrowRight, Camera, BellRing, LineChart, CheckCircle2,
    ShieldCheck, Languages, Smartphone, CheckCheck, Receipt,
    Sunrise, Presentation, Lock,
} from 'lucide-react';
import { formatINR } from '../components/ui';
import { useAuth } from '../lib/auth';

/* The landing page answers one question fast: "What is Verity, and is it for me?" */

const steps = [
    {
        icon: Camera,
        title: 'Capture',
        hindi: 'दर्ज करो',
        body: 'Snap a photo of a bill or paste a payment message. Verity reads it and records it correctly — no typing, no accounting knowledge needed.',
    },
    {
        icon: BellRing,
        title: 'Remember',
        hindi: 'याद रखो',
        body: 'Verity keeps track of who owes you and what you owe. One tap sends a polite WhatsApp reminder in your customer\u2019s language.',
    },
    {
        icon: LineChart,
        title: 'Understand',
        hindi: 'समझो',
        body: 'Every morning, see your money situation in plain words — what came in, what went out, and the one thing that needs you today.',
    },
];

const reassurances = [
    'No accounting words',
    'Works on any phone',
    'Private & secure',
];

export default function LandingPage() {
    const { isAuthenticated, loading } = useAuth();
    const [mounted, setMounted] = useState(false);

    useEffect(() => setMounted(true), []);

    return (
        <div className="min-h-screen flex flex-col">
            {/* Header */}
            <header className="sticky top-0 z-40 bg-paper/85 backdrop-blur-md border-b border-rule">
                <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
                    <Link href="/" className="flex items-center gap-2.5">
                        <span className="w-9 h-9 rounded-xl bg-brand flex items-center justify-center shadow-md shadow-brand/25">
                            <BookOpen size={18} className="text-white" strokeWidth={2.2} />
                        </span>
                        <span className="font-display text-2xl font-semibold tracking-tight text-ink">Verity</span>
                        <span className="hidden lg:block text-[10px] uppercase tracking-[0.18em] text-ink-faint font-semibold mt-1">
                            Digital Munshi
                        </span>
                    </Link>
                    <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-ink-soft">
                        <a href="#how" className="hover:text-ink transition-colors">How it works</a>
                        <a href="#what" className="hover:text-ink transition-colors">What you get</a>
                        <a href="#security" className="hover:text-ink transition-colors">Security</a>
                    </nav>
                    <div className="flex items-center gap-2 sm:gap-3">
                        {mounted && !loading && isAuthenticated && (
                            <Link href="/home" className="text-sm font-semibold text-brand hover:text-brand-strong px-3 py-2">
                                Open my books
                            </Link>
                        )}
                        <Link href="/login" className="text-sm font-semibold text-ink-soft hover:text-ink px-3 py-2">
                            Sign in
                        </Link>
                        <Link
                            href="/register"
                            className="text-sm font-semibold bg-brand hover:bg-brand-strong text-white px-4 py-2 rounded-xl shadow-md shadow-brand/20 transition-all"
                        >
                            Get started
                        </Link>
                    </div>
                </div>
            </header>

            <main className="flex-grow">
                {/* Hero */}
                <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-14 sm:pt-20 lg:pt-24 pb-24">
                    <div className="grid lg:grid-cols-2 gap-14 lg:gap-12 items-center">
                        <div className="fade-up">
                            <p className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-[0.16em] text-brand bg-brand-soft border border-brand/20 rounded-full px-3.5 py-1.5 mb-6">
                                For Indian MSMEs
                            </p>
                            <h1 className="font-display text-4xl sm:text-5xl lg:text-[3.5rem] font-semibold leading-[1.06] tracking-tight text-ink">
                                Like a munshi for your business.
                                <span className="block italic text-brand mt-2">One that never sleeps.</span>
                            </h1>
                            <p className="text-ink-soft text-lg leading-relaxed mt-6 max-w-xl">
                                Verity reads your bills, tracks who owes you money, and tells you
                                how your business is doing — in plain language. No accounting
                                words. No complicated software.
                            </p>
                            <div className="flex flex-wrap items-center gap-4 mt-9">
                                <Link
                                    href="/register"
                                    className="inline-flex items-center gap-2 bg-brand hover:bg-brand-strong text-white font-semibold px-6 py-3.5 rounded-xl shadow-lg shadow-brand/25 transition-all hover:-translate-y-px"
                                >
                                    Open your ledger — free
                                    <ArrowRight size={17} />
                                </Link>
                                <Link href="/login" className="text-sm font-semibold text-ink-soft hover:text-ink underline underline-offset-4 decoration-rule-strong">
                                    I already have a Business ID
                                </Link>
                            </div>
                            <ul className="mt-9 flex flex-wrap gap-x-6 gap-y-2.5">
                                {reassurances.map((point) => (
                                    <li key={point} className="flex items-center gap-2 text-sm text-ink-soft">
                                        <CheckCircle2 size={15} className="text-brand flex-shrink-0" />
                                        {point}
                                    </li>
                                ))}
                            </ul>
                        </div>

                        {/* Product preview — the actual briefing card owners will see */}
                        <div className="relative max-w-md w-full mx-auto fade-up fade-up-2" aria-hidden="true">
                            <div className="hero-glow absolute -inset-12 -z-10" />
                            <div className="card elevated p-6 sm:p-7">
                                <div className="flex items-center justify-between mb-5">
                                    <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink-faint">
                                        Today&apos;s briefing
                                    </p>
                                    <span className="stamp text-danger">1 due</span>
                                </div>
                                <p className="font-display text-[2.75rem] leading-none font-semibold tnum text-ink">
                                    {formatINR(84500)}
                                </p>
                                <p className="text-sm text-ink-soft mt-2">received this month</p>
                                <p className="text-xs text-brand font-semibold mt-1">
                                    That&apos;s 12% higher than last month.
                                </p>
                                <div className="tear-line my-5" />
                                <div className="space-y-2.5 text-sm">
                                    <div className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-haldi/10 border border-haldi/30">
                                        <span className="font-medium text-ink">Ramesh Traders hasn&apos;t paid yet</span>
                                        <span className="tnum font-bold text-ink flex-shrink-0">{formatINR(27400)}</span>
                                    </div>
                                    <div className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-paper-2 border border-rule">
                                        <span className="font-medium text-ink">Rent paid for the shop</span>
                                        <span className="tnum font-bold text-ink flex-shrink-0">{formatINR(18000)}</span>
                                    </div>
                                </div>
                                <div className="mt-5 w-full inline-flex items-center justify-center gap-2 bg-brand text-white text-sm font-semibold py-3 rounded-xl">
                                    <BellRing size={15} />
                                    Remind Ramesh on WhatsApp
                                </div>
                            </div>
                            <div className="card elevated absolute -bottom-7 -right-2 sm:-right-8 px-4 py-3 flex items-center gap-3">
                                <span className="w-9 h-9 rounded-full bg-brand-soft flex items-center justify-center flex-shrink-0">
                                    <CheckCheck size={16} className="text-brand" />
                                </span>
                                <div>
                                    <p className="text-xs font-bold text-ink leading-tight">Reminder sent to Ramesh</p>
                                    <p className="text-[11px] text-ink-faint mt-0.5">on WhatsApp · just now</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </section>

                {/* Quiet reassurance band */}
                <section className="border-y border-rule bg-card/50">
                    <div className="max-w-6xl mx-auto px-4 sm:px-6">
                        <div className="grid sm:grid-cols-3 sm:divide-x divide-rule">
                            {[
                                { icon: LineChart, text: 'Plain language, never jargon' },
                                { icon: Smartphone, text: 'Runs in any browser — nothing to install' },
                                { icon: Lock, text: 'Your records stay yours, always' },
                            ].map((item) => {
                                const Icon = item.icon;
                                return (
                                    <div key={item.text} className="flex items-center justify-center gap-3 py-5 sm:py-6 px-4 border-b sm:border-b-0 border-rule last:border-b-0 sm:last:border-b-0">
                                        <Icon size={17} className="text-brand flex-shrink-0" />
                                        <span className="text-sm font-semibold text-ink-soft text-center sm:text-left">{item.text}</span>
                                    </div>
                                );
                            })}
                        </div>
                    </div>
                </section>

                {/* How it works */}
                <section id="how" className="max-w-6xl mx-auto px-4 sm:px-6 py-20 lg:py-28">
                    <div className="text-center max-w-xl mx-auto mb-14">
                        <p className="text-[11px] font-bold uppercase tracking-[0.22em] text-brand mb-3">How it works</p>
                        <h2 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-ink">
                            Three things. Every day.
                        </h2>
                        <p className="text-ink-soft mt-3">
                            If you can take a photo and read a sentence, you already know how to use Verity.
                        </p>
                    </div>
                    <div className="grid md:grid-cols-3 gap-6">
                        {steps.map((step, i) => {
                            const Icon = step.icon;
                            return (
                                <div key={step.title} className={`card p-7 flex flex-col transition-transform duration-200 hover:-translate-y-1 fade-up fade-up-${i + 1}`}>
                                    <span className="w-12 h-12 rounded-2xl bg-brand-soft flex items-center justify-center mb-6">
                                        <Icon size={21} className="text-brand" />
                                    </span>
                                    <div className="flex items-baseline justify-between mb-2">
                                        <h3 className="font-display text-xl font-semibold text-ink">{step.title}</h3>
                                        <span className="text-xs font-semibold text-ink-faint">{step.hindi}</span>
                                    </div>
                                    <p className="text-sm text-ink-soft leading-relaxed">{step.body}</p>
                                    <p className="mt-auto pt-6 text-[11px] font-bold uppercase tracking-[0.2em] text-rule-strong">
                                        Step {i + 1} of 3
                                    </p>
                                </div>
                            );
                        })}
                    </div>
                </section>

                {/* What you get */}
                <section id="what" className="border-t border-rule bg-card/40">
                    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-20 lg:py-28">
                        <div className="text-center max-w-xl mx-auto mb-14">
                            <p className="text-[11px] font-bold uppercase tracking-[0.22em] text-brand mb-3">What you get</p>
                            <h2 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-ink">
                                Your business, on one calm page.
                            </h2>
                            <p className="text-ink-soft mt-3">
                                Not dashboards full of numbers. Answers you can act on.
                            </p>
                        </div>
                        <div className="grid md:grid-cols-2 gap-6">
                            {/* Morning briefing */}
                            <div className="card p-7 flex flex-col">
                                <div className="flex items-center gap-3.5 mb-4">
                                    <span className="w-11 h-11 rounded-2xl bg-brand-soft flex items-center justify-center flex-shrink-0">
                                        <Sunrise size={19} className="text-brand" />
                                    </span>
                                    <h3 className="font-display text-xl font-semibold text-ink">A morning briefing</h3>
                                </div>
                                <p className="text-sm text-ink-soft leading-relaxed mb-5">
                                    Every morning, one card: what came in, what went out, and the one thing that needs you today.
                                </p>
                                <div className="mt-auto rounded-xl bg-paper-2 border border-rule p-4 text-sm space-y-2.5" aria-hidden="true">
                                    <div className="flex items-center justify-between">
                                        <span className="text-ink-soft">Money in hand</span>
                                        <span className="tnum font-bold text-ink">{formatINR(84500)}</span>
                                    </div>
                                    <div className="flex items-center justify-between">
                                        <span className="text-ink-soft">Spent this month</span>
                                        <span className="tnum font-bold text-ink">{formatINR(31000)}</span>
                                    </div>
                                    <div className="flex items-center gap-2 pt-1">
                                        <span className="w-1.5 h-1.5 rounded-full bg-brand flex-shrink-0" />
                                        <span className="text-xs text-brand font-semibold">You&apos;re saving more than last month.</span>
                                    </div>
                                </div>
                            </div>
                            {/* Bills from photos */}
                            <div className="card p-7 flex flex-col">
                                <div className="flex items-center gap-3.5 mb-4">
                                    <span className="w-11 h-11 rounded-2xl bg-brand-soft flex items-center justify-center flex-shrink-0">
                                        <Receipt size={19} className="text-brand" />
                                    </span>
                                    <h3 className="font-display text-xl font-semibold text-ink">Bills, read from a photo</h3>
                                </div>
                                <p className="text-sm text-ink-soft leading-relaxed mb-5">
                                    Point your camera at any bill. Verity pulls out the shop, the amount and the date — you just confirm.
                                </p>
                                <div className="mt-auto rounded-xl bg-paper-2 border border-rule p-4 text-sm" aria-hidden="true">
                                    <div className="flex items-center justify-between mb-3">
                                        <span className="font-semibold text-ink">Sharma Kirana Store</span>
                                        <span className="tnum font-bold text-ink">{formatINR(4250)}</span>
                                    </div>
                                    <div className="flex flex-wrap gap-2">
                                        <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-brand/10 text-brand border border-brand/20">Read correctly</span>
                                        <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-paper border border-rule text-ink-soft">12 Aug 2026</span>
                                        <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-paper border border-rule text-ink-soft">Paid</span>
                                    </div>
                                </div>
                            </div>
                            {/* WhatsApp reminders */}
                            <div className="card p-7 flex flex-col">
                                <div className="flex items-center gap-3.5 mb-4">
                                    <span className="w-11 h-11 rounded-2xl bg-brand-soft flex items-center justify-center flex-shrink-0">
                                        <BellRing size={19} className="text-brand" />
                                    </span>
                                    <h3 className="font-display text-xl font-semibold text-ink">Reminders that don&apos;t embarrass you</h3>
                                </div>
                                <p className="text-sm text-ink-soft leading-relaxed mb-5">
                                    One tap sends a polite WhatsApp nudge in your customer&apos;s own language — Hindi, English or Hinglish.
                                </p>
                                <div className="mt-auto rounded-xl bg-paper-2 border border-rule p-4" aria-hidden="true">
                                    <div className="rounded-2xl rounded-bl-sm bg-card border border-rule px-3.5 py-2.5 text-xs text-ink-soft leading-relaxed max-w-[85%]">
                                        Namaste Ramesh-ji, a gentle reminder — {formatINR(27400)} is due since Tuesday. Dhanyavaad!
                                    </div>
                                    <div className="flex items-center gap-1.5 mt-2 text-[11px] font-semibold text-brand">
                                        <CheckCheck size={13} />
                                        Sent on WhatsApp
                                    </div>
                                </div>
                            </div>
                            {/* Pitch deck */}
                            <div className="card p-7 flex flex-col">
                                <div className="flex items-center gap-3.5 mb-4">
                                    <span className="w-11 h-11 rounded-2xl bg-brand-soft flex items-center justify-center flex-shrink-0">
                                        <Presentation size={19} className="text-brand" />
                                    </span>
                                    <h3 className="font-display text-xl font-semibold text-ink">Bank- and investor-ready numbers</h3>
                                </div>
                                <p className="text-sm text-ink-soft leading-relaxed mb-5">
                                    When you need a loan or an investor, your story is already written — growth, cash and outlook, in plain words.
                                </p>
                                <div className="mt-auto rounded-xl bg-paper-2 border border-rule p-4" aria-hidden="true">
                                    <div className="flex items-end gap-1.5 h-16 mb-3">
                                        {[32, 48, 40, 62, 78, 96].map((h, i) => (
                                            <div
                                                key={i}
                                                className="flex-1 rounded-t-md"
                                                style={{
                                                    height: `${h}%`,
                                                    background: i === 5 ? 'var(--brand)' : 'color-mix(in srgb, var(--brand) 22%, transparent)',
                                                }}
                                            />
                                        ))}
                                    </div>
                                    <p className="text-xs font-semibold text-brand">Sales up 12% over last month</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </section>

                {/* Trust band — a deliberate dark moment */}
                <section id="security" className="ink-band">
                    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-16 lg:py-24">
                        <div className="max-w-2xl mb-12">
                            <p className="text-[11px] font-bold uppercase tracking-[0.22em] text-[#7cba8d] mb-3">Built on trust</p>
                            <h2 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-[#f0e9da]">
                                A ledger holds your livelihood. We treat it that way.
                            </h2>
                        </div>
                        <div className="grid sm:grid-cols-3 gap-10 sm:gap-8">
                            {[
                                {
                                    icon: ShieldCheck,
                                    title: 'Private by design',
                                    body: 'Your business records are yours alone. Sign-in is protected with secure, encrypted sessions.',
                                },
                                {
                                    icon: Languages,
                                    title: 'Speaks your language',
                                    body: 'Reminders and insights in English, Hindi or Hinglish — whatever you and your customers prefer.',
                                },
                                {
                                    icon: Smartphone,
                                    title: 'Built for real shops',
                                    body: 'Made for phones and slow internet. If it isn\u2019t quick and clear, it doesn\u2019t ship.',
                                },
                            ].map((item) => {
                                const Icon = item.icon;
                                return (
                                    <div key={item.title} className="flex gap-4">
                                        <span className="w-11 h-11 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center flex-shrink-0">
                                            <Icon size={19} className="text-[#7cba8d]" />
                                        </span>
                                        <div>
                                            <h3 className="text-sm font-bold text-[#f0e9da] mb-1.5">{item.title}</h3>
                                            <p className="text-sm leading-relaxed text-[#b9ae97]">{item.body}</p>
                                        </div>
                                    </div>
                                );
                            })}
                        </div>
                    </div>
                </section>

                {/* Closing CTA */}
                <section className="max-w-6xl mx-auto px-4 sm:px-6 py-20 lg:py-28">
                    <div className="card relative overflow-hidden text-center px-6 py-14 sm:px-12 sm:py-16">
                        <div className="hero-glow absolute -top-24 left-1/2 -translate-x-1/2 w-[36rem] h-[24rem] pointer-events-none" aria-hidden="true" />
                        <div className="relative">
                            <p className="text-[11px] font-bold uppercase tracking-[0.22em] text-brand mb-3">Free to start</p>
                            <h2 className="font-display text-3xl sm:text-4xl lg:text-[2.75rem] font-semibold tracking-tight text-ink max-w-2xl mx-auto leading-tight">
                                Your business, understood.
                            </h2>
                            <p className="text-ink-soft mt-4 text-lg max-w-xl mx-auto">
                                Set up takes two minutes. You get a Business ID to sign in with — that&apos;s all there is to remember.
                            </p>
                            <Link
                                href="/register"
                                className="inline-flex items-center gap-2 mt-9 bg-brand hover:bg-brand-strong text-white font-semibold px-8 py-4 rounded-xl shadow-lg shadow-brand/25 transition-all hover:-translate-y-px"
                            >
                                Start free
                                <ArrowRight size={17} />
                            </Link>
                            <p className="text-xs text-ink-faint mt-5">No credit card · No installs · Works on any phone</p>
                        </div>
                    </div>
                </section>
            </main>

            <footer className="border-t border-rule py-8">
                <div className="max-w-6xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-3">
                    <div className="flex items-center gap-2">
                        <span className="w-6 h-6 rounded-lg bg-brand flex items-center justify-center">
                            <BookOpen size={12} className="text-white" strokeWidth={2.4} />
                        </span>
                        <p className="text-xs text-ink-faint">© 2026 Verity · Your Digital Munshi · Made for India&apos;s MSMEs</p>
                    </div>
                    <div className="flex items-center gap-5 text-xs font-semibold text-ink-soft">
                        <a href="#how" className="hover:text-ink">How it works</a>
                        <a href="#security" className="hover:text-ink">Security</a>
                        <Link href="/login" className="hover:text-ink">Sign in</Link>
                    </div>
                </div>
            </footer>
        </div>
    );
}
