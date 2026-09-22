"use client";

import React from 'react';

/* ============================================================
   Verity design system — shared primitives.
   Every page speaks the same language and looks the same.
   ============================================================ */

/* ---------- Money ---------- */

export function formatINR(val: number): string {
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        maximumFractionDigits: 0,
    }).format(val);
}

/** Compact money for tight spaces: ₹1.2L, ₹45k */
export function formatINRCompact(val: number): string {
    const abs = Math.abs(val);
    if (abs >= 1_00_00_000) return `₹${(val / 1_00_00_000).toFixed(1).replace(/\.0$/, '')}Cr`;
    if (abs >= 1_00_000) return `₹${(val / 1_00_000).toFixed(1).replace(/\.0$/, '')}L`;
    if (abs >= 1_000) return `₹${(val / 1_000).toFixed(0)}k`;
    return formatINR(val);
}

/* ---------- Page furniture ---------- */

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
                        <h1 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight text-ink">
                            {title}
                        </h1>
                        {hindi && (
                            <span className="text-sm text-ink-faint font-medium">{hindi}</span>
                        )}
                    </div>
                    {subtitle && (
                        <p className="text-ink-soft mt-1.5 text-[15px] max-w-2xl">{subtitle}</p>
                    )}
                </div>
                {children && <div className="flex items-center gap-3 flex-shrink-0">{children}</div>}
            </div>
            <div className="tear-line mt-5" />
        </div>
    );
}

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

/* ---------- Badge / Stamp ---------- */

export type BadgeTone = 'good' | 'warn' | 'attention' | 'info' | 'neutral';

export function Stamp({
    children,
    tone = 'neutral',
}: {
    children: React.ReactNode;
    tone?: BadgeTone;
}) {
    const tones: Record<BadgeTone, string> = {
        good: 'text-brand',
        warn: 'text-haldi',
        attention: 'text-danger',
        info: 'text-neel',
        neutral: 'text-ink-soft',
    };
    return <span className={`stamp ${tones[tone]}`}>{children}</span>;
}

/* ---------- Buttons ---------- */

const btnBase =
    'inline-flex items-center justify-center gap-2 font-semibold rounded-xl transition-all duration-150 disabled:opacity-55 disabled:pointer-events-none';

export function PrimaryButton({
    children,
    className = '',
    ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
    return (
        <button
            {...props}
            className={`${btnBase} px-5 py-2.5 bg-brand hover:bg-brand-strong text-white text-sm shadow-md shadow-brand/20 hover:-translate-y-px active:translate-y-0 ${className}`}
        >
            {children}
        </button>
    );
}

export function GhostButton({
    children,
    className = '',
    ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
    return (
        <button
            {...props}
            className={`${btnBase} px-4 py-2.5 border border-rule bg-card hover:bg-paper-2 text-ink-soft hover:text-ink text-sm ${className}`}
        >
            {children}
        </button>
    );
}

export function DangerButton({
    children,
    className = '',
    ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
    return (
        <button
            {...props}
            className={`${btnBase} px-4 py-2.5 border border-danger/30 bg-danger/5 hover:bg-danger/10 text-danger text-sm ${className}`}
        >
            {children}
        </button>
    );
}

export function Spinner({ size = 16, className = '' }: { size?: number; className?: string }) {
    return (
        <span
            role="status"
            aria-label="Loading"
            className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
            style={{ width: size, height: size }}
        />
    );
}

/* ---------- Forms ---------- */

export const inputCls =
    'w-full px-3.5 py-2.5 rounded-xl bg-paper-2/60 border border-rule text-ink placeholder:text-ink-faint text-sm outline-none transition-all focus:border-brand focus:ring-2 focus:ring-brand/25';

export const labelCls =
    'block text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint mb-1.5';

/** Labelled form field with an optional plain-language hint and error. */
export function Field({
    label,
    hint,
    error,
    children,
}: {
    label: string;
    hint?: string;
    error?: string | null;
    children: React.ReactNode;
}) {
    return (
        <div>
            <label className={labelCls}>{label}</label>
            {children}
            {error ? (
                <p className="text-xs font-medium text-danger mt-1.5">{error}</p>
            ) : hint ? (
                <p className="hint-text mt-1.5">{hint}</p>
            ) : null}
        </div>
    );
}

/* ---------- Alerts & feedback ---------- */

type AlertTone = 'info' | 'success' | 'warning' | 'danger';

const alertTones: Record<AlertTone, { box: string; iconCls: string }> = {
    info: { box: 'bg-neel/5 border-neel/25', iconCls: 'text-neel' },
    success: { box: 'bg-brand/5 border-brand/25', iconCls: 'text-brand' },
    warning: { box: 'bg-haldi/10 border-haldi/30', iconCls: 'text-haldi' },
    danger: { box: 'bg-danger/5 border-danger/25', iconCls: 'text-danger' },
};

export function Alert({
    tone = 'info',
    title,
    children,
    icon: Icon,
}: {
    tone?: AlertTone;
    title?: string;
    children: React.ReactNode;
    icon?: React.ElementType;
}) {
    const t = alertTones[tone];
    return (
        <div className={`rounded-xl border p-4 flex items-start gap-3 ${t.box}`} role={tone === 'danger' ? 'alert' : undefined}>
            {Icon && <Icon size={18} className={`${t.iconCls} flex-shrink-0 mt-0.5`} />}
            <div>
                {title && <p className={`text-sm font-semibold ${t.iconCls}`}>{title}</p>}
                <div className="text-sm text-ink-soft leading-relaxed">{children}</div>
            </div>
        </div>
    );
}

/* ---------- States ---------- */

export function EmptyState({
    icon: Icon,
    title,
    description,
    action,
}: {
    icon: React.ElementType;
    title: string;
    description: string;
    action?: React.ReactNode;
}) {
    return (
        <div className="card border-dashed p-12 sm:p-16 text-center">
            <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-brand-soft mb-4">
                <Icon size={24} className="text-brand" />
            </div>
            <h3 className="font-display text-xl font-semibold text-ink mb-1.5">{title}</h3>
            <p className="text-sm text-ink-faint max-w-sm mx-auto">{description}</p>
            {action && <div className="mt-6">{action}</div>}
        </div>
    );
}

export function LoadingCard({ label }: { label: string }) {
    return (
        <div className="card p-16 text-center fade-up">
            <Spinner size={26} className="text-brand mb-4" />
            <h3 className="font-display text-lg font-semibold text-ink mb-1.5">{label}</h3>
            <p className="text-sm text-ink-faint">This usually takes just a few seconds.</p>
        </div>
    );
}

export function SkeletonCard({ lines = 3, className = '' }: { lines?: number; className?: string }) {
    return (
        <div className={`card p-6 space-y-4 ${className}`} aria-hidden="true">
            <div className="skeleton h-4 w-1/3" />
            {Array.from({ length: lines }).map((_, i) => (
                <div key={i} className="skeleton h-3" style={{ width: `${85 - i * 15}%` }} />
            ))}
        </div>
    );
}

/* ---------- Stat presentation ---------- */

/**
 * A single important number with a plain-language label and one line of context.
 * The dashboard is built from these — never raw tables of numbers.
 */
export function Stat({
    label,
    value,
    context,
    tone = 'neutral',
    stamp,
    stampTone = 'neutral',
    icon: Icon,
}: {
    label: string;
    value: string;
    context?: string;
    tone?: 'neutral' | 'good' | 'bad';
    stamp?: string;
    stampTone?: BadgeTone;
    icon?: React.ElementType;
}) {
    const valueCls =
        tone === 'good' ? 'text-brand' : tone === 'bad' ? 'text-danger' : 'text-ink';
    return (
        <div className="card p-6">
            <div className="flex items-start justify-between gap-3">
                <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint">
                    {label}
                </p>
                {stamp && <Stamp tone={stampTone}>{stamp}</Stamp>}
            </div>
            <div className="flex items-center gap-2.5 mt-2">
                {Icon && (
                    <span className="w-9 h-9 rounded-xl bg-brand-soft flex items-center justify-center flex-shrink-0">
                        <Icon size={17} className="text-brand" />
                    </span>
                )}
                <span className={`font-display text-2xl sm:text-3xl font-semibold tracking-tight tnum ${valueCls}`}>
                    {value}
                </span>
            </div>
            {context && <p className="text-xs text-ink-soft mt-2 leading-relaxed">{context}</p>}
        </div>
    );
}
