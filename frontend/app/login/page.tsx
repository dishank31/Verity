"use client";

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { API } from '../../lib/api';
import { BookOpen, Loader2, LogIn } from 'lucide-react';
import { PrimaryButton, inputCls, labelCls } from '../../components/ui';

export default function LoginPage() {
    const router = useRouter();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleLogin = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError(null);

        try {
            const formData = new FormData();
            formData.append('username', email);
            formData.append('password', password);

            const res = await API.post('/auth/login', formData, {
                headers: { 'Content-Type': 'multipart/form-data' }
            });

            if (res.data?.access_token) {
                localStorage.setItem('token', res.data.access_token);
                router.push('/');
            } else {
                setError('Invalid response from server.');
            }
        } catch (err: any) {
            setError(err?.response?.data?.detail || 'Login failed. Please check your credentials.');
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
                        <div className="p-3.5 rounded-lg bg-brand/5 border border-brand/20 text-brand text-sm font-medium">
                            {error}
                        </div>
                    )}

                    <div>
                        <label className={labelCls}>Email</label>
                        <input
                            type="email"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            className={inputCls}
                            placeholder="you@business.com"
                            required
                        />
                    </div>

                    <div>
                        <label className={labelCls}>Password</label>
                        <input
                            type="password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            className={inputCls}
                            placeholder="••••••••"
                            required
                        />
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
