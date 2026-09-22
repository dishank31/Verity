"use client";

import React, { useState, useRef } from 'react';
import { Upload, FileText, Image as ImageIcon, CheckCircle2, AlertTriangle, Loader2, Trash2, Plus } from 'lucide-react';
import { SectionLabel, Stamp, PrimaryButton, GhostButton, inputCls } from './ui';
import { API } from '../lib/api';
import { useBusiness } from '../lib/useBusiness';

interface ExtractedTransaction {
    date: string;
    description: string;
    amount: number;
    direction?: 'inflow' | 'outflow';
}

type TabType = 'document' | 'image';

function isoDate(value: unknown): string {
    const d = value ? new Date(String(value)) : null;
    if (!d || isNaN(d.getTime())) return new Date().toISOString().split('T')[0];
    return d.toISOString().split('T')[0];
}

export default function DataIngestion() {
    const { businessId, ready } = useBusiness();
    const [activeTab, setActiveTab] = useState<TabType>('document');
    const [file, setFile] = useState<File | null>(null);
    const [dragOver, setDragOver] = useState(false);
    const [uploading, setUploading] = useState(false);
    const [transactions, setTransactions] = useState<ExtractedTransaction[]>([]);
    const [pendingReviewNote, setPendingReviewNote] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);
    const [savedCount, setSavedCount] = useState<number | null>(null);
    const [error, setError] = useState<string | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const handleFileSelect = (selectedFile: File) => {
        setFile(selectedFile);
        setError(null);
        setSavedCount(null);
        setPendingReviewNote(null);
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        setDragOver(false);
        const droppedFile = e.dataTransfer.files[0];
        if (droppedFile) handleFileSelect(droppedFile);
    };

    const reset = () => {
        setTransactions([]);
        setPendingReviewNote(null);
        setFile(null);
    };

    const handleUpload = async () => {
        if (!file) return;
        if (businessId == null) {
            setError('Please sign in before uploading bills.');
            return;
        }
        setUploading(true);
        setError(null);

        try {
            if (activeTab === 'document') {
                // PDF / CSV / text → parsed invoice data returned for review.
                const formData = new FormData();
                formData.append('file', file);
                const res = await API.post('/upload/document', formData, {
                    headers: { 'Content-Type': 'multipart/form-data' },
                    timeout: 120000,
                });
                const parsed = res.data?.parsed_data ?? {};
                if (parsed.error) throw new Error(parsed.error);
                const total = Number(parsed.total_amount ?? 0);
                if (!total && !(parsed.invoice_number || parsed.seller || parsed.buyer)) {
                    setError("Couldn't extract anything useful from this document. Try a clearer scan.");
                    return;
                }
                const description = [parsed.seller || parsed.buyer, parsed.invoice_number ? `Invoice ${parsed.invoice_number}` : null]
                    .filter(Boolean).join(' — ');
                setTransactions([{
                    date: isoDate(parsed.issue_date),
                    description: description || 'Parsed document entry',
                    amount: total,
                    direction: 'outflow',
                }]);
            } else {
                // Photo of a bill → saved by the backend as a pending_review invoice.
                const formData = new FormData();
                formData.append('file', file);
                const res = await API.post(`/upload/image?business_id=${businessId}`, formData, {
                    headers: { 'Content-Type': 'multipart/form-data' },
                    timeout: 180000,
                });
                const inv = res.data?.invoice;
                setPendingReviewNote(
                    inv
                        ? `Saved for your review — ${inv.counterparty_name || 'unknown party'}, ₹${Number(inv.total_amount || 0).toLocaleString('en-IN')}${inv.invoice_number ? ` (${inv.invoice_number})` : ''}.`
                        : 'Saved for your review.'
                );
                setFile(null);
            }
        } catch (err: unknown) {
            const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
            setError(typeof detail === 'string' ? detail : 'Extraction failed. Please try again.');
        } finally {
            setUploading(false);
        }
    };

    const updateTransaction = (idx: number, field: keyof ExtractedTransaction, value: string | number) => {
        setTransactions(prev => prev.map((t, i) =>
            i === idx ? { ...t, [field]: field === 'amount' ? Number(value) : value } : t
        ));
    };

    const removeTransaction = (idx: number) => {
        setTransactions(prev => prev.filter((_, i) => i !== idx));
    };

    const addTransaction = () => {
        setTransactions(prev => [...prev, { date: new Date().toISOString().split('T')[0], description: '', amount: 0, direction: 'outflow' }]);
    };

    const confirmAndSave = async () => {
        if (businessId == null) {
            setError('Please sign in before saving entries.');
            return;
        }
        setSaving(true);
        setError(null);
        try {
            const payload = {
                transactions: transactions.map(t => ({
                    direction: t.direction === 'inflow' ? 'inflow' : 'outflow',
                    amount: Number(t.amount) || 0,
                    date: t.date,
                    description: t.description,
                    category: 'other',
                })),
            };
            await API.post('/upload/confirm', payload);
            setSavedCount(transactions.length);
            reset();
        } catch (err: unknown) {
            const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
            setError(typeof detail === 'string' ? detail : "Couldn't save these entries. Please try again.");
        } finally {
            setSaving(false);
        }
    };

    const tabs: { key: TabType; label: string; hindi: string; icon: React.ElementType }[] = [
        { key: 'document', label: 'Document', hindi: 'कागज़ात', icon: FileText },
        { key: 'image', label: 'Image / Receipt', hindi: 'तस्वीर', icon: ImageIcon },
    ];

    return (
        <div className="ledger-card overflow-hidden">
            {/* Tabs */}
            <div className="flex border-b border-rule">
                {tabs.map((tab) => {
                    const Icon = tab.icon;
                    const isActive = activeTab === tab.key;
                    return (
                        <button
                            key={tab.key}
                            onClick={() => { setActiveTab(tab.key); reset(); setError(null); setSavedCount(null); }}
                            className={`flex-1 flex items-center justify-center gap-2.5 px-4 py-4 text-sm font-semibold transition-colors border-b-2 -mb-px ${
                                isActive
                                    ? 'border-brand text-brand bg-brand/5'
                                    : 'border-transparent text-ink-faint hover:text-ink hover:bg-paper-2/50'
                            }`}
                        >
                            <Icon size={16} />
                            <span>{tab.label}</span>
                            <span className="text-xs font-normal text-ink-faint hidden sm:inline">({tab.hindi})</span>
                        </button>
                    );
                })}
            </div>

            <div className="p-6">
                {/* Success state */}
                {savedCount !== null && (
                    <div className="mb-6 p-4 rounded-lg bg-mehndi/5 border border-mehndi/20 flex items-center gap-3">
                        <CheckCircle2 size={18} className="text-mehndi flex-shrink-0" />
                        <div>
                            <p className="text-sm font-semibold text-mehndi">Entries saved to the books</p>
                            <p className="text-xs text-ink-faint mt-0.5">{savedCount} transaction{savedCount !== 1 ? 's' : ''} recorded successfully.</p>
                        </div>
                    </div>
                )}

                {/* Pending-review note (image flow) */}
                {pendingReviewNote && (
                    <div className="mb-6 p-4 rounded-xl bg-haldi/10 border border-haldi/30 flex items-start gap-3">
                        <CheckCircle2 size={18} className="text-haldi flex-shrink-0 mt-0.5" />
                        <div>
                            <p className="text-sm font-semibold text-ink">Bill captured</p>
                            <p className="text-xs text-ink-soft mt-0.5">
                                {pendingReviewNote} Find it under{' '}
                                <a href="/bills" className="font-semibold text-brand hover:underline">Bills to Review</a>{' '}
                                to confirm it.
                            </p>
                        </div>
                    </div>
                )}

                {/* Error state */}
                {error && (
                    <div className="mb-6 p-4 rounded-xl bg-danger/5 border border-danger/25 flex items-start gap-3">
                        <AlertTriangle size={18} className="text-danger flex-shrink-0 mt-0.5" />
                        <p className="text-sm font-medium text-danger">{error}</p>
                    </div>
                )}

                {/* Dropzone */}
                {transactions.length === 0 && (
                    <>
                        <div
                            onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                            onDragLeave={() => setDragOver(false)}
                            onDrop={handleDrop}
                            onClick={() => fileInputRef.current?.click()}
                            className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-all ${
                                dragOver
                                    ? 'border-brand bg-brand/5'
                                    : 'border-rule hover:border-rule-strong hover:bg-paper-2/30'
                            }`}
                        >
                            <input
                                ref={fileInputRef}
                                type="file"
                                className="hidden"
                                accept={activeTab === 'document' ? '.pdf,.csv,.txt' : 'image/*'}
                                onChange={(e) => e.target.files?.[0] && handleFileSelect(e.target.files[0])}
                            />
                            <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-paper-2 mb-3">
                                <Upload size={20} className="text-ink-faint" />
                            </div>
                            {file ? (
                                <div>
                                    <p className="text-sm font-semibold text-ink">{file.name}</p>
                                    <p className="text-xs text-ink-faint mt-1">{(file.size / 1024).toFixed(1)} KB — ready to extract</p>
                                </div>
                            ) : (
                                <div>
                                    <p className="text-sm font-semibold text-ink">
                                        Drop your {activeTab === 'document' ? 'document' : 'receipt photo'} here
                                    </p>
                                    <p className="text-xs text-ink-faint mt-1">
                                        or click to browse — {activeTab === 'document' ? 'PDF, CSV, TXT' : 'JPG, PNG'}
                                    </p>
                                </div>
                            )}
                        </div>

                        {file && (
                            <div className="mt-4 flex justify-end">
                                <PrimaryButton onClick={handleUpload} disabled={uploading || !ready}>
                                    {uploading ? <Loader2 size={15} className="animate-spin" /> : <Upload size={15} />}
                                    {uploading ? 'Extracting…' : activeTab === 'document' ? 'Extract Transactions' : 'Capture Bill'}
                                </PrimaryButton>
                            </div>
                        )}
                    </>
                )}

                {/* Review extracted transactions */}
                {transactions.length > 0 && (
                    <div className="space-y-4">
                        <div className="flex items-center justify-between">
                            <SectionLabel>Review Extracted Entries</SectionLabel>
                            <Stamp tone="warn">{transactions.length} found</Stamp>
                        </div>

                        <div className="space-y-2">
                            {transactions.map((txn, idx) => (
                                <div key={idx} className="flex flex-col sm:flex-row gap-2 sm:gap-3 p-3 rounded-lg bg-paper-2/50 border border-rule">
                                    <input
                                        type="date"
                                        value={txn.date}
                                        onChange={(e) => updateTransaction(idx, 'date', e.target.value)}
                                        className={`${inputCls} sm:w-36 text-xs`}
                                    />
                                    <select
                                        value={txn.direction ?? 'outflow'}
                                        onChange={(e) => updateTransaction(idx, 'direction', e.target.value)}
                                        className={`${inputCls} sm:w-28 text-xs`}
                                        aria-label="Direction"
                                    >
                                        <option value="outflow">Money out</option>
                                        <option value="inflow">Money in</option>
                                    </select>
                                    <input
                                        type="text"
                                        value={txn.description}
                                        onChange={(e) => updateTransaction(idx, 'description', e.target.value)}
                                        className={`${inputCls} flex-1 text-xs`}
                                        placeholder="Description"
                                    />
                                    <div className="flex gap-2">
                                        <input
                                            type="number"
                                            value={txn.amount}
                                            onChange={(e) => updateTransaction(idx, 'amount', e.target.value)}
                                            className={`${inputCls} sm:w-28 text-xs tnum`}
                                            placeholder="Amount"
                                        />
                                        <button
                                            onClick={() => removeTransaction(idx)}
                                            className="p-2 rounded-lg text-ink-faint hover:text-brand hover:bg-brand/5 transition-colors"
                                            title="Remove"
                                        >
                                            <Trash2 size={15} />
                                        </button>
                                    </div>
                                </div>
                            ))}
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                            <GhostButton onClick={addTransaction}>
                                <Plus size={15} />
                                Add Row
                            </GhostButton>
                            <div className="flex gap-2">
                                <GhostButton onClick={() => reset()}>
                                    Discard
                                </GhostButton>
                                <PrimaryButton onClick={confirmAndSave} disabled={saving}>
                                    {saving ? <Loader2 size={15} className="animate-spin" /> : <CheckCircle2 size={15} />}
                                    {saving ? 'Saving…' : 'Save to Books'}
                                </PrimaryButton>
                            </div>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}
