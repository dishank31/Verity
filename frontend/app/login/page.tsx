"use client";

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { BookOpen, Loader2, LogIn, Eye, EyeOff } from 'lucide-react';
import { PrimaryButton, inputCls, labelCls } from '../../components/ui';
import { useAuth } from '../../lib/auth';

export default function LoginPage() {
    const router = useRouter();
    const { login } = useAuth();
    const [businessId, setBusinessId] = useState('');
    const [password, setPassword] = useState('');
    const [showPassword, setShowPassword] = useState(false);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleLogin = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError(null);
        try {
            await login(businessId.trim(), password);
            router.push('/home');
        } catch (err) {
            const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
            setError(typeof detail === 'string' ? detail : 'Invalid Business ID or password.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-[70vh] flex items-center justify-center">
            <div className="w-full max-w-md">
                <div className="text-center mb-8">
                    <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-brand/10 mb-4 -rotate-3">
                        <BookOpen size={26} className="text-brand" />
                    </div>
                    <h1 className="font-display text-3xl font-semibold text-ink">Welcome back</h1>
                    <p className="text-sm text-ink-faint mt-2">Your munshi has been keeping the books warm.</p>
                </div>

                <form onSubmit={handleLogin} className="ledger-card p-6 sm:p-8 space-y-5">
                    {error && (
                        <div className="p-3.5 rounded-xl bg-danger/5 border border-danger/25 text-danger text-sm font-medium">
                            {error}
                        </div>
                    )}

                    <div>
                        <label className={labelCls}>Business ID</label>
                        <input
                            type="text"
                            value={businessId}
                            onChange={(e) => setBusinessId(e.target.value.toUpperCase())}
                            className={inputCls}
                            placeholder="VRT-SHARM-MUM-01"
                            autoComplete="username"
                            required
                            suppressHydrationWarning
                        />
                        <p className="text-xs text-ink-faint mt-1.5">The ID you received when you registered your business.</p>
                    </div>

                    <div>
                        <label className={labelCls}>Password</label>
                        <div className="relative">
                            <input
                                type={showPassword ? 'text' : 'password'}
                                value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                className={`${inputCls} pr-11`}
                                placeholder="••••••••"
                                autoComplete="current-password"
                                required
                            />
                            <button
                                type="button"
                                onClick={() => setShowPassword((s) => !s)}
                                className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-faint hover:text-ink"
                                aria-label={showPassword ? 'Hide password' : 'Show password'}
                            >
                                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                            </button>
                        </div>
                    </div>

                    <PrimaryButton type="submit" disabled={loading} className="w-full">
                        {loading ? <Loader2 size={15} className="animate-spin" /> : <LogIn size={15} />}
                        {loading ? 'Signing in…' : 'Sign In'}
                    </PrimaryButton>

                    <p className="text-center text-sm text-ink-faint">
                        New to Verity?{' '}
                        <Link href="/register" className="text-brand font-semibold hover:underline">
                            Open your ledger
                        </Link>
                    </p>
                </form>
            </div>
        </div>
    );
}
