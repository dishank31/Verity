"use client";

import React, { useState } from 'react';
import { API } from '../../../lib/api';
import { SendReminderRequest, ReminderResponse } from '../../../types';
import { Send, MessageCircle, CheckCircle2, AlertTriangle, Loader2 } from 'lucide-react';
import { PageHeader, SectionLabel, Stamp, PrimaryButton, Field, inputCls, Alert } from '../../../components/ui';

const TONE_OPTIONS = [
    { value: 'polite', label: 'Polite (नम्र)' },
    { value: 'professional', label: 'Professional (औपचारिक)' },
    { value: 'firm', label: 'Firm (दृढ़)' },
    { value: 'urgent', label: 'Urgent (तुरंत)' },
];

const LANGUAGE_OPTIONS = [
    { value: 'english', label: 'English' },
    { value: 'hindi', label: 'हिंदी (Hindi)' },
    { value: 'hinglish', label: 'Hinglish' },
];

export default function SendReminderPage() {
    const [formData, setFormData] = useState<SendReminderRequest>({
        business_id: 0,
        customer_name: "",
        customer_phone: "+91",
        invoice_number: "",
        amount_due: 0,
        due_date: new Date().toISOString().split('T')[0],
        days_overdue: 0,
        preferred_tone: "polite",
        preferred_language: "english"
    });

    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState<ReminderResponse | null>(null);
    const [error, setError] = useState<string | null>(null);

    const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
        const { name, value, type } = e.target;
        setFormData(prev => ({
            ...prev,
            [name]: type === 'number' ? Number(value) : value
        }));
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError(null);
        setResult(null);

        try {
            const res = await API.post('/actions/send_whatsapp_reminder', formData);
            setResult(res.data);
        } catch (err) {
            // Show the real reason instead of pretending a message went out.
            const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
            setError(typeof detail === 'string'
                ? detail
                : "The reminder couldn't be sent. Check the details and try again.");
        } finally {
            setLoading(false);
        }
    };

    return (
        <div>
            <PageHeader
                title="Payment Reminders"
                hindi="याद"
                subtitle="Someone hasn't paid yet? Verity writes them a polite WhatsApp reminder — in the tone and language you choose."
            />

            <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
                {/* Form */}
                <div className="lg:col-span-3">
                    <form onSubmit={handleSubmit} className="card p-6 sm:p-8 space-y-6">
                        <SectionLabel>Who owes you?</SectionLabel>

                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                            <Field label="Customer's name">
                                <input
                                    type="text"
                                    name="customer_name"
                                    value={formData.customer_name}
                                    onChange={handleChange}
                                    className={inputCls}
                                    placeholder="e.g. Ramesh Traders"
                                    required
                                />
                            </Field>
                            <Field label="Their WhatsApp number" hint="With country code, e.g. +919876543210">
                                <input
                                    type="tel"
                                    name="customer_phone"
                                    value={formData.customer_phone}
                                    onChange={handleChange}
                                    className={`${inputCls} tnum`}
                                    placeholder="+91…"
                                    required
                                />
                            </Field>
                            <Field label="Bill number" hint="So they know which bill this is about">
                                <input
                                    type="text"
                                    name="invoice_number"
                                    value={formData.invoice_number}
                                    onChange={handleChange}
                                    className={inputCls}
                                    placeholder="e.g. INV-1042"
                                    required
                                />
                            </Field>
                            <Field label="How much is owed? (₹)">
                                <input
                                    type="number"
                                    name="amount_due"
                                    value={formData.amount_due || ''}
                                    onChange={handleChange}
                                    className={`${inputCls} tnum`}
                                    min="1"
                                    required
                                />
                            </Field>
                            <Field label="When was it due?">
                                <input
                                    type="date"
                                    name="due_date"
                                    value={formData.due_date}
                                    onChange={handleChange}
                                    className={inputCls}
                                    required
                                />
                            </Field>
                            <Field label="Days past due" hint="Leave 0 if it isn't late yet">
                                <input
                                    type="number"
                                    name="days_overdue"
                                    value={formData.days_overdue || 0}
                                    onChange={handleChange}
                                    className={`${inputCls} tnum`}
                                    min="0"
                                />
                            </Field>
                        </div>

                        <div className="tear-line" />

                        <SectionLabel>How should it sound?</SectionLabel>

                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                            <Field label="Tone" hint="How firm should the reminder feel?">
                                <select
                                    name="preferred_tone"
                                    value={formData.preferred_tone}
                                    onChange={handleChange}
                                    className={inputCls}
                                >
                                    {TONE_OPTIONS.map(o => (
                                        <option key={o.value} value={o.value}>{o.label}</option>
                                    ))}
                                </select>
                            </Field>
                            <Field label="Language" hint="The language your customer reads">
                                <select
                                    name="preferred_language"
                                    value={formData.preferred_language}
                                    onChange={handleChange}
                                    className={inputCls}
                                >
                                    {LANGUAGE_OPTIONS.map(o => (
                                        <option key={o.value} value={o.value}>{o.label}</option>
                                    ))}
                                </select>
                            </Field>
                        </div>

                        <div className="pt-2">
                            <PrimaryButton type="submit" disabled={loading} className="w-full sm:w-auto">
                                {loading ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} />}
                                {loading ? 'Sending…' : 'Send the reminder'}
                            </PrimaryButton>
                        </div>
                    </form>
                </div>

                {/* Result / Preview */}
                <div className="lg:col-span-2 space-y-6">
                    <div className="card p-6">
                        <SectionLabel>How it works</SectionLabel>
                        <ul className="mt-4 space-y-3 text-sm text-ink-soft leading-relaxed">
                            <li className="flex gap-3">
                                <span className="flex-shrink-0 w-6 h-6 rounded-full bg-brand/10 text-brand text-xs font-bold flex items-center justify-center">1</span>
                                Verity drafts a polite reminder in your chosen tone and language.
                            </li>
                            <li className="flex gap-3">
                                <span className="flex-shrink-0 w-6 h-6 rounded-full bg-brand/10 text-brand text-xs font-bold flex items-center justify-center">2</span>
                                It goes to your customer&apos;s WhatsApp — you&apos;ll see exactly what was sent.
                            </li>
                            <li className="flex gap-3">
                                <span className="flex-shrink-0 w-6 h-6 rounded-full bg-brand/10 text-brand text-xs font-bold flex items-center justify-center">3</span>
                                Gentle follow-ups recover money while keeping the relationship warm.
                            </li>
                        </ul>
                    </div>

                    {error && (
                        <Alert tone="danger" title="Couldn't send the reminder" icon={AlertTriangle}>
                            {error}
                        </Alert>
                    )}

                    {result && (
                        <div className="card overflow-hidden fade-up">
                            <div className={`p-5 border-b border-rule flex items-center gap-3 ${result.delivery?.status === 'error' ? 'bg-danger/5' : 'bg-brand/5'}`}>
                                <div className={`w-10 h-10 rounded-full flex items-center justify-center ${result.delivery?.status === 'error' ? 'bg-danger/10' : 'bg-brand/10'}`}>
                                    <MessageCircle size={18} className={result.delivery?.status === 'error' ? 'text-danger' : 'text-brand'} />
                                </div>
                                <div>
                                    <p className="text-sm font-bold text-ink">
                                        {result.delivery?.status === 'sent' ? 'Reminder sent'
                                            : result.delivery?.status === 'mock' ? 'Drafted (demo mode)'
                                            : result.delivery?.status === 'error' ? "Couldn't deliver"
                                            : 'Reminder ready'}
                                    </p>
                                    <p className="text-xs text-ink-faint">{result.message}</p>
                                </div>
                                <div className="ml-auto">
                                    {result.delivery?.status === 'mock' ? (
                                        <Stamp tone="warn">Demo</Stamp>
                                    ) : result.delivery?.status === 'error' ? (
                                        <Stamp tone="attention">Failed</Stamp>
                                    ) : (
                                        <Stamp tone="good"><CheckCircle2 size={11} /> Sent</Stamp>
                                    )}
                                </div>
                            </div>

                            {/* Honesty about demo mode */}
                            {result.delivery?.status === 'mock' && (
                                <p className="px-5 pt-4 text-xs text-haldi font-medium">
                                    Demo mode: WhatsApp isn&apos;t connected yet, so no real message went out.
                                </p>
                            )}
                            {result.delivery?.status === 'error' && result.delivery.error && (
                                <p className="px-5 pt-4 text-xs text-danger font-medium">
                                    WhatsApp said: {result.delivery.error}
                                </p>
                            )}

                            {result.delivery?.body && (
                                <div className="p-5">
                                    <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint">
                                        What was written
                                    </span>
                                    <div className="mt-3 p-4 rounded-xl rounded-tl-none bg-paper-2 border border-rule text-sm text-ink-soft leading-relaxed">
                                        {result.delivery.body}
                                    </div>
                                    <p className="mt-3 text-xs text-ink-faint flex items-center gap-1.5">
                                        <MessageCircle size={12} />
                                        for {result.delivery.to}
                                    </p>
                                </div>
                            )}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
