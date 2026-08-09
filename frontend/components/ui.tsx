"use client";

import React from 'react';

/* Shared "Digital Munshi" primitives — keep every page on the same ledger. */

export function formatINR(val: number): string {
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        maximumFractionDigits: 0,
    }).format(val);
}

/** Page header — ledger title, Hindi subtitle, and right-side actions. */
export function PageHeader({
    title,
    hindi,
    subtitle,
    children,
}: {
    title: string;
    hindi?: string;
    subtitle?: string;
    children?: React.ReactNode;
}) {
    return (
        <div className="mb-8">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
                <div>
                    <div className="flex items-baseline gap-3">
                        <h1 className="font-display text-4xl font-semibold tracking-tight text-ink">
                            {title}
                        </h1>
                        {hindi && (
                            <span className="text-sm text-ink-faint font-medium">{hindi}</span>
                        )}
                    </div>
                    {subtitle && (
                        <p className="text-ink-soft mt-1.5 text-[15px]">{subtitle}</p>
                    )}
                </div>
                {children && <div className="flex items-center gap-3 flex-shrink-0">{children}</div>}
            </div>
            <div className="tear-line mt-5" />
        </div>
    );
}

/** Section label — small caps with a rule. */
export function SectionLabel({ children }: { children: React.ReactNode }) {
    return (
        <div className="flex items-center gap-3 mb-4">
            <span className="text-[11px] font-bold uppercase tracking-[0.16em] text-ink-faint">
                {children}
            </span>
            <div className="flex-1 tear-line" />
        </div>
    );
}

/** Rubber-stamp badge. */
export function Stamp({
    children,
    tone = 'red',
}: {
    children: React.ReactNode;
    tone?: 'red' | 'green' | 'amber' | 'neel' | 'ink';
}) {
    const tones: Record<string, string> = {
        red: 'text-brand',
        green: 'text-mehndi',
        amber: 'text-haldi',
        neel: 'text-neel',
        ink: 'text-ink-soft',
    };
    return <span className={`stamp ${tones[tone]}`}>{children}</span>;
}

/** Primary action button — brand red. */
export function PrimaryButton({
    children,
    className = '',
    ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
    return (
        <button
            {...props}
            className={`inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-brand hover:bg-brand-deep text-white text-sm font-semibold shadow-md shadow-brand/25 transition-all hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:pointer-events-none ${className}`}
        >
            {children}
        </button>
    );
}

/** Ghost/secondary button. */
export function GhostButton({
    children,
    className = '',
    ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
    return (
        <button
            {...props}
            className={`inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg border border-rule bg-card hover:bg-paper-2 text-ink-soft hover:text-ink text-sm font-semibold transition-all disabled:opacity-60 disabled:pointer-events-none ${className}`}
        >
            {children}
        </button>
    );
}

/** Ledger input. */
export const inputCls =
    'w-full px-3.5 py-2.5 rounded-lg bg-paper-2/60 border border-rule text-ink placeholder:text-ink-faint text-sm focus:border-brand focus:ring-1 focus:ring-brand/40 outline-none transition-all';

export const labelCls =
    'block text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint mb-1.5';

/** Business ID control used across pages. */
export function BusinessIdInput({
    value,
    onChange,
}: {
    value: number;
    onChange: (v: number) => void;
}) {
    return (
        <div className="relative">
            <span className="absolute left-3 top-1/2 -translate-y-1/2 text-[10px] font-bold text-ink-faint uppercase tracking-wider">
                Biz
            </span>
            <input
                type="number"
                value={value}
                onChange={(e) => onChange(Number(e.target.value))}
                className="w-24 pl-9 pr-2 py-2.5 rounded-lg bg-paper-2/60 border border-rule text-sm font-semibold tnum text-ink focus:border-brand focus:ring-1 focus:ring-brand/40 outline-none transition-all"
            />
        </div>
    );
}
