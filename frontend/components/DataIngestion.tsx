"use client";

import React, { useState, useRef, useEffect } from 'react';
import Link from 'next/link';
import { Upload, FileText, Image as ImageIcon, CheckCircle2, AlertTriangle, Loader2, Trash2, Plus, ArrowRight } from 'lucide-react';
import { SectionLabel, Stamp, PrimaryButton, GhostButton, inputCls } from './ui';
import { API } from '../lib/api';
import { useBusiness } from '../lib/useBusiness';
import type { ExtractedInvoice, JobResultResponse, JobStatusResponse } from '../types';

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
    const [jobState, setJobState] = useState<{ jobId: string; status: string } | null>(null);
    const [extractedInvoice, setExtractedInvoice] = useState<{
        invoice: ExtractedInvoice;
        duplicate: boolean;
        warnings: string[];
    } | null>(null);
    const [transactions, setTransactions] = useState<ExtractedTransaction[]>([]);
    const [saving, setSaving] = useState(false);
    const [savedCount, setSavedCount] = useState<number | null>(null);
    const [error, setError] = useState<string | null>(null);
    const fileInputRef = useRef<HTMLInputElement>(null);
    const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
    const cancelledRef = useRef(false);

    useEffect(() => {
        cancelledRef.current = false;
        return () => {
            cancelledRef.current = true;
            if (pollTimerRef.current) clearTimeout(pollTimerRef.current);
        };
    }, []);

    const stopPolling = () => {
        if (pollTimerRef.current) {
            clearTimeout(pollTimerRef.current);
            pollTimerRef.current = null;
        }
    };

    const handleFileSelect = (selectedFile: File) => {
        stopPolling();
        setFile(selectedFile);
        setError(null);
        setSavedCount(null);
        setExtractedInvoice(null);
        setJobState(null);
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        setDragOver(false);
        const droppedFile = e.dataTransfer.files[0];
        if (droppedFile) handleFileSelect(droppedFile);
    };

    const reset = () => {
        stopPolling();
        setTransactions([]);
        setExtractedInvoice(null);
        setJobState(null);
        setFile(null);
    };

    const pollJobStatus = async (jobId: string, attempts = 0) => {
        if (cancelledRef.current) return;
        if (attempts > 90) {
            setError('Processing is taking longer than expected. Check Bills to Review in a moment.');
            setUploading(false);
            setJobState(null);
            return;
        }

        try {
            const statusRes = await API.get<JobStatusResponse>(`/jobs/${jobId}`);
            if (cancelledRef.current) return;
            const st = statusRes.data.status;
            setJobState({ jobId, status: st });

            if (st === 'completed') {
                const resData = await API.get<JobResultResponse>(`/jobs/${jobId}/result`);
                if (cancelledRef.current) return;
                const payload = resData.data.result;
                const inv = payload?.invoice || payload?.extracted_invoice;
                if (inv) {
                    setExtractedInvoice({
                        invoice: inv,
                        duplicate: Boolean(payload?.duplicate_detected),
                        warnings: payload?.validation_warnings ?? inv.validation_warnings ?? [],
                    });
                } else {
                    setError('Invoice processed, but no details were returned.');
                }
                setFile(null);
                setUploading(false);
                return;
            }

            if (st === 'failed') {
                setError(statusRes.data.error_message || 'Invoice extraction failed. Please try a clearer photo.');
                setUploading(false);
                return;
            }

            pollTimerRef.current = setTimeout(() => {
                void pollJobStatus(jobId, attempts + 1);
            }, 1500);
        } catch (err: unknown) {
            if (cancelledRef.current) return;
            const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
            setError(typeof detail === 'string' ? detail : 'Could not check processing status.');
            setUploading(false);
        }
    };

    const handleUpload = async () => {
        if (!file) return;
        if (businessId == null) {
            setError('Please sign in before uploading bills.');
            return;
        }
        setUploading(true);
        setError(null);
        setExtractedInvoice(null);
        setJobState(null);

        try {
            if (activeTab === 'document') {
                const formData = new FormData();
                formData.append('file', file);
                const res = await API.post('/upload/document', formData, {
                    headers: { 'Content-Type': 'multipart/form-data' },
                    timeout: 120000,
                });
                const parsed = res.data?.parsed_data ?? {};
                if (parsed.error) throw new Error(parsed.error);
                const total = Number(parsed.total_amount ?? 0);
                if (!total && !(parsed.invoice_number || parsed.seller_name || parsed.seller || parsed.buyer_name || parsed.buyer)) {
                    setError("Couldn't extract anything useful from this document. Try a clearer scan.");
                    setUploading(false);
                    return;
                }
                const party = parsed.seller_name || parsed.seller || parsed.buyer_name || parsed.buyer;
                const description = [party, parsed.invoice_number ? `Invoice ${parsed.invoice_number}` : null]
                    .filter(Boolean).join(' — ');
                setTransactions([{
                    date: isoDate(parsed.issue_date || parsed.invoice_date),
                    description: description || 'Parsed document entry',
                    amount: total,
                    direction: parsed.direction === 'inflow' ? 'inflow' : 'outflow',
                }]);
                setUploading(false);
            } else {
                // Queue background invoice OCR + AI extraction job (HTTP 202), then poll status.
                const formData = new FormData();
                formData.append('file', file);
                const res = await API.post('/jobs/invoice?workflow_status=pending_review', formData, {
                    headers: { 'Content-Type': 'multipart/form-data' },
                    timeout: 30000,
                });
                const jobId: string | undefined = res.data?.job_id;
                if (!jobId) {
                    throw new Error('Server did not return a job identifier.');
                }
                setJobState({ jobId, status: res.data?.status || 'pending' });
                void pollJobStatus(jobId);
            }
        } catch (err: unknown) {
            const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
            const msg = err instanceof Error ? err.message : null;
            setError(typeof detail === 'string' ? detail : (msg || 'Extraction failed. Please try again.'));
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
        { key: 'image', label: 'Invoice / Receipt OCR', hindi: 'तस्वीर', icon: ImageIcon },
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

                {/* Background job processing indicator */}
                {uploading && jobState && (
                    <div className="mb-6 p-4 rounded-xl bg-neel/5 border border-neel/25 flex items-center gap-3">
                        <Loader2 size={18} className="text-neel animate-spin flex-shrink-0" />
                        <div>
                            <p className="text-sm font-semibold text-ink">
                                {jobState.status === 'pending' ? 'Queued for OCR extraction…' : 'Reading invoice text & validating amounts…'}
                            </p>
                            <p className="text-xs text-ink-faint mt-0.5">Job {jobState.jobId.slice(0, 8)} · status: {jobState.status}</p>
                        </div>
                    </div>
                )}

                {/* Extracted invoice result (OCR job completed) */}
                {extractedInvoice && (
                    <div className="mb-6 p-5 rounded-xl bg-brand/5 border border-brand/25 space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                                <CheckCircle2 size={18} className="text-brand" />
                                <span className="text-sm font-semibold text-ink">
                                    {extractedInvoice.duplicate ? 'Duplicate invoice detected (already saved)' : 'Invoice extracted & saved for review'}
                                </span>
                            </div>
                            <Stamp tone={extractedInvoice.duplicate ? 'warn' : 'good'}>
                                {extractedInvoice.invoice.payment_status || 'unknown'}
                            </Stamp>
                        </div>

                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-card p-3.5 rounded-lg border border-rule">
                            <div>
                                <p className="text-ink-faint">Party</p>
                                <p className="font-semibold text-ink truncate">
                                    {extractedInvoice.invoice.counterparty_name || extractedInvoice.invoice.seller_name || 'Unknown'}
                                </p>
                            </div>
                            <div>
                                <p className="text-ink-faint">Invoice #</p>
                                <p className="font-semibold text-ink">{extractedInvoice.invoice.invoice_number || '—'}</p>
                            </div>
                            <div>
                                <p className="text-ink-faint">Total</p>
                                <p className="font-semibold text-ink tnum">
                                    ₹{Number(extractedInvoice.invoice.total_amount || 0).toLocaleString('en-IN')}
                                </p>
                            </div>
                            <div>
                                <p className="text-ink-faint">Tax / GST</p>
                                <p className="font-semibold text-ink tnum">
                                    ₹{Number(extractedInvoice.invoice.tax_amount || 0).toLocaleString('en-IN')}
                                </p>
                            </div>
                        </div>

                        {(extractedInvoice.invoice.seller_gstin || extractedInvoice.invoice.buyer_gstin) && (
                            <p className="text-xs text-ink-soft">
                                {extractedInvoice.invoice.seller_gstin ? `Seller GSTIN: ${extractedInvoice.invoice.seller_gstin} ` : ''}
                                {extractedInvoice.invoice.buyer_gstin ? `· Buyer GSTIN: ${extractedInvoice.invoice.buyer_gstin}` : ''}
                            </p>
                        )}

                        {extractedInvoice.warnings.length > 0 && (
                            <div className="p-3 rounded-lg bg-haldi/10 border border-haldi/30 text-xs text-ink-soft space-y-1">
                                <p className="font-semibold text-haldi">Review notices:</p>
                                {extractedInvoice.warnings.map((w, i) => (
                                    <p key={i}>• {w}</p>
                                ))}
                            </div>
                        )}

                        <div className="flex items-center justify-between pt-1">
                            <Link href="/bills" className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand hover:underline">
                                Review & confirm in Bills to Review <ArrowRight size={13} />
                            </Link>
                            <GhostButton onClick={() => setExtractedInvoice(null)} className="!py-1.5 !px-3 text-xs">
                                Upload another
                            </GhostButton>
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
                                accept={activeTab === 'document' ? '.pdf,.csv,.txt' : '.jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf'}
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
                                        Drop your {activeTab === 'document' ? 'document' : 'invoice photo or PDF'} here
                                    </p>
                                    <p className="text-xs text-ink-faint mt-1">
                                        or click to browse — {activeTab === 'document' ? 'PDF, CSV, TXT' : 'JPG, JPEG, PNG, WebP, PDF'}
                                    </p>
                                </div>
                            )}
                        </div>

                        {file && (
                            <div className="mt-4 flex justify-end">
                                <PrimaryButton onClick={handleUpload} disabled={uploading || !ready}>
                                    {uploading ? <Loader2 size={15} className="animate-spin" /> : <Upload size={15} />}
                                    {uploading ? 'Processing…' : activeTab === 'document' ? 'Extract Transactions' : 'Extract & Save for Review'}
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
