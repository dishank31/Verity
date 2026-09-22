"use client";

import React, { useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { API } from '../../lib/api';
import {
    BookOpen, Loader2, ArrowLeft, ArrowRight, Check, Copy,
    Building2, MapPin, FileText, User, Eye, EyeOff, PartyPopper,
} from 'lucide-react';
import { PrimaryButton, GhostButton, inputCls, labelCls } from '../../components/ui';

const STEPS = [
    { id: 1, label: 'Business', icon: Building2 },
    { id: 2, label: 'Location', icon: MapPin },
    { id: 3, label: 'Registration', icon: FileText },
    { id: 4, label: 'Account', icon: User },
    { id: 5, label: 'Review', icon: Check },
    { id: 6, label: 'Done', icon: PartyPopper },
];

interface FormData {
    business_name: string;
    owner_name: string;
    business_type: string;
    industry: string;
    city: string;
    area: string;
    state: string;
    pincode: string;
    address: string;
    gstin: string;
    udyam_number: string;
    email: string;
    phone: string;
    password: string;
    confirm_password: string;
}

const initialData: FormData = {
    business_name: '', owner_name: '', business_type: '', industry: '',
    city: '', area: '', state: '', pincode: '', address: '',
    gstin: '', udyam_number: '',
    email: '', phone: '', password: '', confirm_password: '',
};

export default function RegisterPage() {
    const router = useRouter();
    const [step, setStep] = useState(1);
    const [data, setData] = useState<FormData>(initialData);
    const [showPassword, setShowPassword] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [businessUid, setBusinessUid] = useState<string | null>(null);
    const [copied, setCopied] = useState(false);
    const submittingRef = useRef(false);

    const set = (k: keyof FormData) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
        setData((d) => ({ ...d, [k]: e.target.value }));

    const canNext = (): boolean => {
        if (step === 1) return data.business_name.trim() !== '' && data.owner_name.trim() !== '';
        if (step === 4) {
            return (
                data.email.trim() !== '' &&
                data.password.length >= 8 &&
                data.password === data.confirm_password
            );
        }
        return true;
    };

    const next = () => { setError(null); if (canNext()) setStep((s) => Math.min(s + 1, 6)); };
    const back = () => { setError(null); setStep((s) => Math.max(s - 1, 1)); };

    const submit = async () => {
        if (submittingRef.current) return; // block double-clicks / StrictMode re-invokes
        submittingRef.current = true;
        setLoading(true);
        setError(null);
        try {
            const payload: Record<string, string> = {};
            (Object.keys(data) as (keyof FormData)[]).forEach((k) => {
                if (data[k].trim() !== '') payload[k] = data[k].trim();
            });
            const res = await API.post('/auth/register', payload);
            setBusinessUid(res.data.business_uid);
            // Registration sets the refresh cookie; fetch an access token via refresh.
            try {
                const { restoreSession } = await import('../../lib/api');
                await restoreSession();
            } catch { /* user can log in manually */ }
            setStep(6);
        } catch (err: unknown) {
            const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
            setError(typeof detail === 'string' ? detail : 'Registration failed. Please check your details.');
        } finally {
            setLoading(false);
            submittingRef.current = false;
        }
    };

    const copyUid = () => {
        if (businessUid) {
            navigator.clipboard.writeText(businessUid);
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
        }
    };

    return (
        <div className="min-h-[70vh] flex items-center justify-center py-6">
            <div className="w-full max-w-xl">
                <div className="text-center mb-6">
                    <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-brand/10 mb-4 -rotate-3">
                        <BookOpen size={26} className="text-brand" />
                    </div>
                    <h1 className="font-display text-3xl font-semibold text-ink">Open your ledger</h1>
                    <p className="text-sm text-ink-faint mt-2">Set up your business in a few short steps.</p>
                </div>

                {/* Progress indicator */}
                <div className="flex items-center justify-between mb-8 px-2">
                    {STEPS.map((s, i) => {
                        const Icon = s.icon;
                        const active = step === s.id;
                        const done = step > s.id;
                        return (
                            <React.Fragment key={s.id}>
                                <div className="flex flex-col items-center gap-1.5">
                                    <div className={`w-9 h-9 rounded-full flex items-center justify-center border-2 transition-colors ${
                                        done ? 'bg-mehndi border-mehndi text-white'
                                        : active ? 'border-brand text-brand bg-brand/5'
                                        : 'border-rule text-ink-faint'
                                    }`}>
                                        {done ? <Check size={15} /> : <Icon size={15} />}
                                    </div>
                                    <span className={`text-[10px] font-medium hidden sm:block ${active ? 'text-ink' : 'text-ink-faint'}`}>
                                        {s.label}
                                    </span>
                                </div>
                                {i < STEPS.length - 1 && (
                                    <div className={`flex-1 h-0.5 mx-1 rounded ${step > s.id ? 'bg-mehndi' : 'bg-rule'}`} />
                                )}
                            </React.Fragment>
                        );
                    })}
                </div>

                <div className="ledger-card p-6 sm:p-8">
                    {error && (
                        <div className="mb-5 p-3.5 rounded-xl bg-danger/5 border border-danger/25 text-danger text-sm font-medium">
                            {error}
                        </div>
                    )}

                    {/* Step 1: Business */}
                    {step === 1 && (
                        <div className="space-y-5">
                            <h2 className="font-display text-xl font-semibold text-ink">Tell us about your business</h2>
                            <div>
                                <label className={labelCls}>Business name *</label>
                                <input className={inputCls} value={data.business_name} onChange={set('business_name')} placeholder="Sharma General Store" />
                            </div>
                            <div>
                                <label className={labelCls}>Owner name *</label>
                                <input className={inputCls} value={data.owner_name} onChange={set('owner_name')} placeholder="Ramesh Sharma" />
                            </div>
                            <div className="grid sm:grid-cols-2 gap-4">
                                <div>
                                    <label className={labelCls}>Business type</label>
                                    <select className={inputCls} value={data.business_type} onChange={set('business_type')}>
                                        <option value="">Select…</option>
                                        <option>Retail</option><option>Wholesale</option><option>Manufacturing</option>
                                        <option>Services</option><option>Food & Beverage</option><option>Other</option>
                                    </select>
                                </div>
                                <div>
                                    <label className={labelCls}>Industry</label>
                                    <input className={inputCls} value={data.industry} onChange={set('industry')} placeholder="Grocery" />
                                </div>
                            </div>
                        </div>
                    )}

                    {/* Step 2: Location */}
                    {step === 2 && (
                        <div className="space-y-5">
                            <h2 className="font-display text-xl font-semibold text-ink">Where are you located?</h2>
                            <div className="grid sm:grid-cols-2 gap-4">
                                <div>
                                    <label className={labelCls}>City</label>
                                    <input className={inputCls} value={data.city} onChange={set('city')} placeholder="Mumbai" />
                                </div>
                                <div>
                                    <label className={labelCls}>Area</label>
                                    <input className={inputCls} value={data.area} onChange={set('area')} placeholder="Andheri" />
                                </div>
                                <div>
                                    <label className={labelCls}>State</label>
                                    <input className={inputCls} value={data.state} onChange={set('state')} placeholder="Maharashtra" />
                                </div>
                                <div>
                                    <label className={labelCls}>Pincode</label>
                                    <input className={inputCls} value={data.pincode} onChange={set('pincode')} placeholder="400053" />
                                </div>
                            </div>
                            <div>
                                <label className={labelCls}>Address</label>
                                <input className={inputCls} value={data.address} onChange={set('address')} placeholder="Shop 12, MG Road" />
                            </div>
                        </div>
                    )}

                    {/* Step 3: Registration identifiers */}
                    {step === 3 && (
                        <div className="space-y-5">
                            <h2 className="font-display text-xl font-semibold text-ink">Registration details</h2>
                            <p className="text-sm text-ink-faint -mt-2">Optional — you can add these later.</p>
                            <div>
                                <label className={labelCls}>GSTIN</label>
                                <input className={inputCls} value={data.gstin} onChange={set('gstin')} placeholder="22AAAAA0000A1Z5" />
                            </div>
                            <div>
                                <label className={labelCls}>Udyam number</label>
                                <input className={inputCls} value={data.udyam_number} onChange={set('udyam_number')} placeholder="UDYAM-XX-00-0000000" />
                            </div>
                        </div>
                    )}

                    {/* Step 4: Account */}
                    {step === 4 && (
                        <div className="space-y-5">
                            <h2 className="font-display text-xl font-semibold text-ink">Create your account</h2>
                            <div>
                                <label className={labelCls}>Email *</label>
                                <input type="email" className={inputCls} value={data.email} onChange={set('email')} placeholder="you@business.com" autoComplete="email" />
                            </div>
                            <div>
                                <label className={labelCls}>Phone</label>
                                <input className={inputCls} value={data.phone} onChange={set('phone')} placeholder="9876543210" />
                            </div>
                            <div>
                                <label className={labelCls}>Password *</label>
                                <div className="relative">
                                    <input type={showPassword ? 'text' : 'password'} className={`${inputCls} pr-11`} value={data.password} onChange={set('password')} placeholder="Min. 8 characters" autoComplete="new-password" />
                                    <button type="button" onClick={() => setShowPassword((s) => !s)} className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-faint hover:text-ink" aria-label="Toggle password">
                                        {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                                    </button>
                                </div>
                                <p className="text-xs text-ink-faint mt-1.5">At least 8 characters with a letter and a number.</p>
                            </div>
                            <div>
                                <label className={labelCls}>Confirm password *</label>
                                <input type={showPassword ? 'text' : 'password'} className={inputCls} value={data.confirm_password} onChange={set('confirm_password')} placeholder="Re-enter password" autoComplete="new-password" />
                                {data.confirm_password && data.password !== data.confirm_password && (
                                    <p className="text-xs text-danger mt-1.5">Passwords do not match.</p>
                                )}
                            </div>
                        </div>
                    )}

                    {/* Step 5: Review */}
                    {step === 5 && (
                        <div className="space-y-5">
                            <h2 className="font-display text-xl font-semibold text-ink">Review your details</h2>
                            <dl className="divide-y divide-rule text-sm">
                                {[
                                    ['Business', data.business_name],
                                    ['Owner', data.owner_name],
                                    ['Type', data.business_type],
                                    ['Industry', data.industry],
                                    ['City', data.city],
                                    ['State', data.state],
                                    ['GSTIN', data.gstin],
                                    ['Udyam', data.udyam_number],
                                    ['Email', data.email],
                                    ['Phone', data.phone],
                                ].filter(([, v]) => v).map(([k, v]) => (
                                    <div key={k} className="flex justify-between py-2.5">
                                        <dt className="text-ink-faint">{k}</dt>
                                        <dd className="font-medium text-ink text-right">{v}</dd>
                                    </div>
                                ))}
                            </dl>
                        </div>
                    )}

                    {/* Step 6: Success / BusinessID */}
                    {step === 6 && (
                        <div className="text-center space-y-5 py-4">
                            <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-mehndi/10">
                                <PartyPopper size={30} className="text-mehndi" />
                            </div>
                            <h2 className="font-display text-2xl font-semibold text-ink">Your ledger is open!</h2>
                            <p className="text-sm text-ink-faint">Save your Business ID — you&apos;ll use it to sign in.</p>
                            <div className="ledger-card bg-haldi/10 border-haldi/30 p-5">
                                <p className="text-xs text-ink-faint uppercase tracking-wider mb-1.5">Your Business ID</p>
                                <div className="flex items-center justify-center gap-3">
                                    <span className="font-display text-2xl font-bold text-ink tracking-wider">{businessUid}</span>
                                    <button onClick={copyUid} className="p-2 rounded-lg hover:bg-haldi/20 text-ink-faint hover:text-ink transition-colors" aria-label="Copy Business ID">
                                        {copied ? <Check size={17} className="text-mehndi" /> : <Copy size={17} />}
                                    </button>
                                </div>
                            </div>
                            <PrimaryButton onClick={() => router.push('/home')} className="w-full">
                                Go to your briefing <ArrowRight size={15} />
                            </PrimaryButton>
                        </div>
                    )}

                    {/* Nav buttons */}
                    {step < 6 && (
                        <div className="flex items-center justify-between mt-8 pt-5 border-t border-rule">
                            {step > 1 ? (
                                <GhostButton onClick={back} type="button"><ArrowLeft size={15} /> Back</GhostButton>
                            ) : (
                                <Link href="/login" className="inline-flex items-center py-2.5 text-sm text-ink-faint hover:text-ink font-medium">Already registered? Sign in</Link>
                            )}
                            {step < 5 ? (
                                <PrimaryButton onClick={next} type="button" disabled={!canNext()}>
                                    Next <ArrowRight size={15} />
                                </PrimaryButton>
                            ) : (
                                <PrimaryButton onClick={submit} type="button" disabled={loading}>
                                    {loading ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}
                                    {loading ? 'Creating…' : 'Create my ledger'}
                                </PrimaryButton>
                            )}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
