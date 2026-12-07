"use client";

import React, { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { API } from '../../lib/api';
import {
    ReceiptText, CheckCircle2, XCircle, Loader2, ImageIcon,
    ArrowRight, AlertTriangle,
} from 'lucide-react';
import { PageHeader, SectionLabel, Stamp, formatINR, PrimaryButton, DangerButton, EmptyState, LoadingCard, Alert } from '../../components/ui';
import { useBusiness } from '../../lib/useBusiness';

/* Bills you photographed, waiting for a quick yes/no before they enter the books. */

interface PendingInvoice {
    id: number;
    counterparty_name: string | null;
    seller_gstin?: string | null;
    buyer_gstin?: string | null;
    invoice_number: string | null;
    subtotal?: number;
    total_amount: number;
    tax_amount: number;
    issue_date: string | null;
    due_date: string | null;
    direction: string;
    payment_status: string;
    source_file_path: string | null;
    validation_warnings?: string[] | null;
}

function ProtectedBillImage({ invoiceId, alt }: { invoiceId: number; alt: string }) {
    const [src, setSrc] = useState<string | null>(null);
    const [failed, setFailed] = useState(false);

    useEffect(() => {
        let active = true;
        let objectUrl: string | null = null;
        API.get(`/upload/${invoiceId}/file`, { responseType: 'blob' })
            .then((res) => {
                if (!active) return;
                objectUrl = URL.createObjectURL(res.data);
                setSrc(objectUrl);
            })
            .catch(() => {
                if (active) setFailed(true);
            });
        return () => {
            active = false;
            if (objectUrl) URL.revokeObjectURL(objectUrl);
        };
    }, [invoiceId]);

    if (failed) return <ImageIcon size={28} className="text-ink-faint" />;
    if (!src) return <Loader2 size={20} className="animate-spin text-ink-faint" />;
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={src} alt={alt} className="w-full h-full object-cover" />;
}

function fmtDate(iso: string | null): string {
    if (!iso) return '—';
    const d = new Date(iso);
    return isNaN(d.getTime()) ? '—' : d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}

export default function BillsPage() {
    const router = useRouter();
    const { ready } = useBusiness();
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
    }, [ready, loadPending]);

    const act = async (inv: PendingInvoice, action: 'confirm' | 'reject') => {
        setBusyId(inv.id);
        setNotice(null);
        try {
            await API.post(`/upload/${inv.id}/${action}`);
            setInvoices(prev => (prev ?? []).filter(i => i.id !== inv.id));
            setNotice(
                action === 'confirm'
                    ? `Confirmed — ${formatINR(inv.total_amount)}${inv.direction === 'outflow' ? ' payable' : ' receivable'}${inv.counterparty_name ? ` (${inv.counterparty_name})` : ''}.`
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
                    action={<PrimaryButton onClick={() => router.push('/home')}>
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
                                    <div className="bg-paper-2 border-b sm:border-b-0 sm:border-r border-rule min-h-[140px] flex items-center justify-center">
                                        {inv.source_file_path ? (
                                            <ProtectedBillImage
                                                invoiceId={inv.id}
                                                alt={inv.counterparty_name ? `Bill photo for ${inv.counterparty_name}` : 'Bill photo'}
                                            />
                                        ) : (
                                            <ImageIcon size={28} className="text-ink-faint" />
                                        )}
                                    </div>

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
                                                {inv.direction === 'outflow' ? 'You paid / owe' : 'You receive'}
                                            </Stamp>
                                        </div>

                                        <p className="font-display text-2xl font-semibold text-ink tnum">
                                            {formatINR(inv.total_amount)}
                                        </p>
                                        <p className="hint-text mt-1">
                                            Due {fmtDate(inv.due_date)}
                                            {inv.tax_amount ? ` · Tax ${formatINR(inv.tax_amount)}` : ''}
                                            {inv.seller_gstin ? ` · GSTIN ${inv.seller_gstin}` : ''}
                                        </p>

                                        {inv.validation_warnings && inv.validation_warnings.length > 0 && (
                                            <div className="mt-2 p-2.5 rounded-lg bg-haldi/10 border border-haldi/30 text-xs text-ink-soft flex items-start gap-2">
                                                <AlertTriangle size={14} className="text-haldi flex-shrink-0 mt-0.5" />
                                                <span>{inv.validation_warnings[0]}</span>
                                            </div>
                                        )}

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
