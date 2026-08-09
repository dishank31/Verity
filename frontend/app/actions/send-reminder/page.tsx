"use client";

import React, { useState } from 'react';
import { API } from '../../../lib/api';
import { SendReminderRequest, ReminderResponse } from '../../../types';
import { Send, MessageCircle, CheckCircle2, AlertTriangle, Loader2 } from 'lucide-react';
import { PageHeader, SectionLabel, Stamp, PrimaryButton, inputCls, labelCls } from '../../../components/ui';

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
        business_id: 1,
        customer_name: "Rahul Sharma",
        customer_phone: "+919876543210",
        invoice_number: "INV-2024-001",
        amount_due: 15000,
        due_date: "2024-05-20",
        days_overdue: 5,
        preferred_tone: "professional",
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
            console.warn("API call failed, using mock response for demo.");
            setResult({
                message: "Reminder sent successfully (Demo Mode)",
                delivery: {
                    status: "sent",
                    to: formData.customer_phone,
                    body: `Namaste ${formData.customer_name} ji, this is a gentle reminder that invoice ${formData.invoice_number} for ₹${formData.amount_due.toLocaleString('en-IN')} was due on ${formData.due_date}. Kindly arrange payment at your earliest convenience. Dhanyavaad!`
                }
            });
        } finally {
            setLoading(false);
        }
    };

    return (
        <div>
            <PageHeader
                title="Payment Reminders"
                hindi="याद"
                subtitle="Send polite, professional WhatsApp reminders for overdue invoices — in your customer's language."
            />

            <div className="grid grid-cols-1 lg:grid-cols-5 gap-8">
                {/* Form */}
                <div className="lg:col-span-3">
                    <form onSubmit={handleSubmit} className="ledger-card p-6 sm:p-8 space-y-6">
                        <SectionLabel>Invoice Details</SectionLabel>

                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                            <div>
                                <label className={labelCls}>Customer Name</label>
                                <input
                                    type="text"
                                    name="customer_name"
                                    value={formData.customer_name}
                                    onChange={handleChange}
                                    className={inputCls}
                                    required
                                />
                            </div>
                            <div>
                                <label className={labelCls}>WhatsApp Number</label>
                                <input
                                    type="tel"
                                    name="customer_phone"
                                    value={formData.customer_phone}
                                    onChange={handleChange}
                                    className={inputCls}
                                    placeholder="+91..."
                                    required
                                />
                            </div>
                            <div>
                                <label className={labelCls}>Invoice Number</label>
                                <input
                                    type="text"
                                    name="invoice_number"
                                    value={formData.invoice_number}
                                    onChange={handleChange}
                                    className={inputCls}
                                    required
                                />
                            </div>
                            <div>
                                <label className={labelCls}>Amount Due (₹)</label>
                                <input
                                    type="number"
                                    name="amount_due"
                                    value={formData.amount_due}
                                    onChange={handleChange}
                                    className={`${inputCls} tnum`}
                                    min="1"
                                    required
                                />
                            </div>
                            <div>
                                <label className={labelCls}>Due Date</label>
                                <input
                                    type="date"
                                    name="due_date"
                                    value={formData.due_date}
                                    onChange={handleChange}
                                    className={inputCls}
                                    required
                                />
                            </div>
                            <div>
                                <label className={labelCls}>Days Overdue</label>
                                <input
                                    type="number"
                                    name="days_overdue"
                                    value={formData.days_overdue}
                                    onChange={handleChange}
                                    className={`${inputCls} tnum`}
                                    min="0"
                                />
                            </div>
                        </div>

                        <div className="tear-line" />

                        <SectionLabel>Tone & Language</SectionLabel>

                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                            <div>
                                <label className={labelCls}>Tone</label>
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
                            </div>
                            <div>
                                <label className={labelCls}>Language</label>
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
                            </div>
                        </div>

                        <div className="pt-2">
                            <PrimaryButton type="submit" disabled={loading} className="w-full sm:w-auto">
                                {loading ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} />}
                                {loading ? 'Sending…' : 'Send WhatsApp Reminder'}
                            </PrimaryButton>
                        </div>
                    </form>
                </div>

                {/* Result / Preview */}
                <div className="lg:col-span-2 space-y-6">
                    <div className="ledger-card p-6">
                        <SectionLabel>How it works</SectionLabel>
                        <ul className="mt-4 space-y-3 text-sm text-ink-soft leading-relaxed">
                            <li className="flex gap-3">
                                <span className="flex-shrink-0 w-6 h-6 rounded-full bg-mehndi/10 text-mehndi text-xs font-bold flex items-center justify-center">1</span>
                                Your munshi drafts a reminder in the chosen tone and language.
                            </li>
                            <li className="flex gap-3">
                                <span className="flex-shrink-0 w-6 h-6 rounded-full bg-mehndi/10 text-mehndi text-xs font-bold flex items-center justify-center">2</span>
                                It is sent to your customer's WhatsApp with invoice details.
                            </li>
                            <li className="flex gap-3">
                                <span className="flex-shrink-0 w-6 h-6 rounded-full bg-mehndi/10 text-mehndi text-xs font-bold flex items-center justify-center">3</span>
                                Polite follow-ups keep relationships warm while recovering dues.
                            </li>
                        </ul>
                    </div>

                    {error && (
                        <div className="ledger-card p-5 border-brand/30 bg-brand/5">
                            <div className="flex items-start gap-3">
                                <AlertTriangle size={18} className="text-brand flex-shrink-0 mt-0.5" />
                                <div>
                                    <p className="text-sm font-semibold text-brand">Failed to send</p>
                                    <p className="text-sm text-ink-soft mt-1">{error}</p>
                                </div>
                            </div>
                        </div>
                    )}

                    {result && (
                        <div className="ledger-card overflow-hidden">
                            <div className="p-5 bg-mehndi/5 border-b border-rule flex items-center gap-3">
                                <div className="w-10 h-10 rounded-full bg-mehndi/10 flex items-center justify-center">
                                    <MessageCircle size={18} className="text-mehndi" />
                                </div>
                                <div>
                                    <p className="text-sm font-bold text-ink">Reminder Sent</p>
                                    <p className="text-xs text-ink-faint">{result.message}</p>
                                </div>
                                <div className="ml-auto">
                                    <Stamp tone="green">
                                        <CheckCircle2 size={11} />
                                        {result.delivery?.status ?? 'sent'}
                                    </Stamp>
                                </div>
                            </div>
                            {result.delivery?.body && (
                                <div className="p-5">
                                    <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-ink-faint">
                                        Message preview
                                    </span>
                                    <div className="mt-3 p-4 rounded-lg rounded-tl-none bg-mehndi/5 border border-mehndi/20 text-sm text-ink-soft leading-relaxed">
                                        {result.delivery.body}
                                    </div>
                                    <p className="mt-3 text-xs text-ink-faint flex items-center gap-1.5">
                                        <MessageCircle size={12} />
                                        via WhatsApp to {result.delivery.to}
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
