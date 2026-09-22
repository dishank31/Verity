"use client";

import React, { useCallback, useEffect, useState } from 'react';
import { API } from '../../lib/api';
import {
    ReceiptText, CheckCircle2, XCircle, Loader2, ImageIcon,
    ArrowRight,
} from 'lucide-react';
import { PageHeader, SectionLabel, Stamp, formatINR, PrimaryButton, DangerButton, EmptyState, LoadingCard, Alert } from '../../components/ui';
import { useBusiness } from '../../lib/useBusiness';

/* Bills you photographed, waiting for a quick yes/no before they enter the books. */

interface PendingInvoice {
    id: number;
    counterparty_name: string | null;
    invoice_number: string | null;
    total_amount: number;
    tax_amount: number;
    issue_date: string | null;
    due_date: string | null;
    direction: string;
    payment_status: string;
    source_file_path: string | null;
}

function fmtDate(iso: string | null): string {
    if (!iso) return '—';
    const d = new Date(iso);
    return isNaN(d.getTime()) ? '—' : d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

export default function BillsPage() {
    const { businessId, ready } = useBusiness();
    const [invoices, setInvoices] = useState<PendingInvoice[] | null>(null);
    const [busyId, setBusyId] = useState<number | null>(null);
    const [notice, setNotice] = useState<string | null>(null);

    const loadPending = useCallback(async () => {
        try {
            const res = await API.get('/upload/pending');
            setInvoices(res.data.invoices ?? []);
        } catch {
            setInvoices([]);
        }
    }, []);

    useEffect(() => {
        if (ready) void loadPending();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [ready]);

    const act = async (inv: PendingInvoice, action: 'confirm' | 'reject') => {
        setBusyId(inv.id);
        setNotice(null);
        try {
            await API.post(`/upload/${inv.id}/${action}`);
            setInvoices(prev => (prev ?? []).filter(i => i.id !== inv.id));
            setNotice(
                action === 'confirm'
                    ? `Added to your books — ${formatINR(inv.total_amount)}${inv.direction === 'outflow' ? ' paid out' : ' received'}${inv.counterparty_name ? ` for ${inv.counterparty_name}` : ''}.`
                    : `Discarded. It won't appear in your books.`
            );
        } catch {
            setNotice('Something went wrong. Please try again.');
        } finally {
            setBusyId(null);
        }
    };

    return (
        <div>
            <PageHeader
                title="Bills to Review"
                hindi="बिल"
                subtitle="These are bills you photographed. Verity read them — give them a quick check, then add the good ones to your books."
            />

            {notice && (
                <div className="mb-6 fade-up">
                    <Alert tone={notice.startsWith('Discard') ? 'info' : 'success'} icon={CheckCircle2}>{notice}</Alert>
                </div>
            )}

            {!ready || invoices === null ? (
                <LoadingCard label="Fetching your pending bills…" />
            ) : invoices.length === 0 ? (
                <EmptyState
                    icon={ReceiptText}
                    title="Nothing waiting right now"
                    description='Photograph a bill from your Home page ("Add to your books") and it will appear here for a quick check.'
                    action={<PrimaryButton onClick={() => window.location.href = '/home'}>
                        Go Home <ArrowRight size={15} />
                    </PrimaryButton>}
                />
            ) : (
                <div className="space-y-5">
                    <SectionLabel>{invoices.length} bill{invoices.length !== 1 ? 's' : ''} waiting</SectionLabel>

                    <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
                        {invoices.map((inv) => (
                            <div key={inv.id} className="card overflow-hidden fade-up">
                                <div className="grid sm:grid-cols-[180px_1fr]">
                                    {/* The original photo */}
                                    <div className="bg-paper-2 border-b sm:border-b-0 sm:border-r border-rule min-h-[140px] flex items-center justify-center">
                                        {inv.source_file_path ? (
                                            // eslint-disable-next-line @next/next/no-img-element
                                            <img
                                                src={`${API.defaults.baseURL}/upload/${inv.id}/file`}
                                                alt={inv.counterparty_name ? `Bill photo for ${inv.counterparty_name}` : 'Bill photo'}
                                                loading="lazy"
                                                className="w-full h-full object-cover"
                                            />
                                        ) : (
                                            <ImageIcon size={28} className="text-ink-faint" />
                                        )}
                                    </div>

                                    {/* What Verity read */}
                                    <div className="p-5">
                                        <div className="flex items-start justify-between gap-3 mb-3">
                                            <div>
                                                <h3 className="font-semibold text-ink text-sm">
                                                    {inv.counterparty_name || 'Unknown party'}
                                                </h3>
                                                <p className="hint-text mt-0.5 tnum">
                                                    {inv.invoice_number ? `Bill #${inv.invoice_number} · ` : ''}
                                                    Issued {fmtDate(inv.issue_date)}
                                                </p>
                                            </div>
                                            <Stamp tone={inv.direction === 'outflow' ? 'attention' : 'good'}>
                                                {inv.direction === 'outflow' ? 'You paid' : 'You received'}
                                            </Stamp>
                                        </div>

                                        <p className="font-display text-2xl font-semibold text-ink tnum">
                                            {formatINR(inv.total_amount)}
                                        </p>
                                        <p className="hint-text mt-1">
                                            Due {fmtDate(inv.due_date)}
                                            · Read by Verity — please double-check the amount before confirming.
                                        </p>

                                        <div className="flex gap-2 mt-4">
                                            <PrimaryButton
                                                onClick={() => act(inv, 'confirm')}
                                                disabled={busyId === inv.id}
                                                className="flex-1 !py-2"
                                            >
                                                {busyId === inv.id ? <Loader2 size={14} className="animate-spin" /> : <CheckCircle2 size={14} />}
                                                Looks right — add it
                                            </PrimaryButton>
                                            <DangerButton
                                                onClick={() => act(inv, 'reject')}
                                                disabled={busyId === inv.id}
                                            >
                                                <XCircle size={14} />
                                                Discard
                                            </DangerButton>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
