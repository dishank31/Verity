"use client";

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { API } from '../../lib/api';
import { BookOpen, Loader2, UserPlus } from 'lucide-react';
import { PrimaryButton, inputCls, labelCls } from '../../components/ui';

export default function RegisterPage() {
    const router = useRouter();
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [businessName, setBusinessName] = useState('');
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleRegister = async (e: React.FormEvent) => {
        e.preventDefault();
        setLoading(true);
        setError(null);

        try {
            await API.post('/auth/register', {
                email,
                password,
                business_name: businessName || undefined
            });

            // Auto-login after registration
            const formData = new FormData();
            formData.append('username', email);
            formData.append('password', password);

            const loginRes = await API.post('/auth/login', formData, {
                headers: { 'Content-Type': 'multipart/form-data' }
            });

            if (loginRes.data?.access_token) {
                localStorage.setItem('token', loginRes.data.access_token);
                router.push('/');
            } else {
                router.push('/login');
            }
        } catch (err: any) {
            setError(err?.response?.data?.detail || 'Registration failed. Please try again.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="min-h-[70vh] flex items-center justify-center">
            <div className="w-full max-w-md">
                <div className="text-center mb-8">
                    <div className="inline-flex items-center justify-center w-14 h-14 rounded-xl bg-mehndi/10 mb-4 -rotate-3">
                        <BookOpen size={26} className="text-mehndi" />
                    </div>
                    <h1 className="font-display text-3xl font-semibold text-ink">Open your ledger</h1>
                    <p className="text-sm text-ink-faint mt-2">Every great business deserves a good munshi.</p>
                </div>

                <form onSubmit={handleRegister} className="ledger-card p-6 sm:p-8 space-y-5">
                    {error && (
                        <div className="p-3.5 rounded-lg bg-brand/5 border border-brand/20 text-brand text-sm font-medium">
                            {error}
                        </div>
                    )}

                    <div>
                        <label className={labelCls}>Business Name <span className="text-ink-faint font-normal">(optional)</span></label>
                        <input
                            type="text"
                            value={businessName}
                            onChange={(e) => setBusinessName(e.target.value)}
                            className={inputCls}
                            placeholder="Sharma General Store"
                        />
                    </div>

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
                            minLength={6}
                            required
                        />
                    </div>

                    <PrimaryButton type="submit" disabled={loading} className="w-full">
                        {loading ? <Loader2 size={15} className="animate-spin" /> : <UserPlus size={15} />}
                        {loading ? 'Creating account…' : 'Create Account'}
                    </PrimaryButton>

                    <p className="text-center text-sm text-ink-faint">
                        Already have an account?{' '}
                        <Link href="/login" className="text-brand font-semibold hover:underline">
                            Sign in
                        </Link>
                    </p>
                </form>
            </div>
        </div>
    );
}
