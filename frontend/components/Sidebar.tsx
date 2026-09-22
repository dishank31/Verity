"use client";

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
    Sun, Moon, Home, BellRing, Globe, Zap, Presentation,
    BookOpen, LogOut, LogIn, Menu, X, ReceiptText
} from 'lucide-react';
import { useAuth } from '../lib/auth';

/* Navigation is grouped the way an owner thinks, not how software is built. */
const navLinks = [
    { name: 'Home', hindi: 'घर', path: '/home', icon: Home, desc: 'Today\u2019s briefing' },
    { name: 'Bills to Review', hindi: 'बिल', path: '/bills', icon: ReceiptText, desc: 'Photos you captured' },
    { name: 'Reminders', hindi: 'याद', path: '/actions/send-reminder', icon: BellRing, desc: 'WhatsApp nudges' },
    { name: 'What Verity Noticed', hindi: 'सूझ', path: '/insights', icon: Zap, desc: 'Things to know' },
    { name: 'Market News', hindi: 'बाज़ार', path: '/research', icon: Globe, desc: 'For your business' },
    { name: 'Pitch Deck', hindi: 'कहानी', path: '/pitchdeck', icon: Presentation, desc: 'Your business story' },
];

interface NavContentProps {
    isDark: boolean;
    isAuthenticated: boolean;
    loggingOut: boolean;
    onToggleTheme: () => void;
    onLogout: () => void;
}

function NavContent({ isDark, isAuthenticated, loggingOut, onToggleTheme, onLogout }: NavContentProps) {
    const pathname = usePathname();
    return (
        <div className="flex flex-col h-full">
            {/* Brand */}
            <Link href="/" className="flex items-center gap-3 px-5 pt-6 pb-5 group">
                <div className="relative w-10 h-10 rounded-xl bg-brand flex items-center justify-center shadow-md shadow-brand/25 rotate-[-3deg] group-hover:rotate-0 transition-transform duration-300">
                    <BookOpen size={20} className="text-white" strokeWidth={2.2} />
                </div>
                <div className="leading-tight">
                    <span className="block font-display text-2xl font-semibold tracking-tight text-ink">
                        Verity
                    </span>
                    <span className="block text-[10px] uppercase tracking-[0.18em] text-ink-faint font-semibold">
                        Your Digital Munshi
                    </span>
                </div>
            </Link>

            <div className="tear-line mx-5" />

            {/* Nav */}
            <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Main">
                {navLinks.map((link) => {
                    const isActive = pathname === link.path;
                    const Icon = link.icon;
                    return (
                        <Link
                            key={link.path}
                            href={link.path}
                            aria-current={isActive ? 'page' : undefined}
                            className={`group flex items-center gap-3 px-3 py-2.5 rounded-xl transition-all duration-200 border ${
                                isActive
                                    ? 'bg-card border-rule shadow-sm'
                                    : 'border-transparent hover:bg-card/60 hover:border-rule/60'
                            }`}
                        >
                            <span
                                className={`flex-shrink-0 w-8 h-8 rounded-lg flex items-center justify-center transition-colors ${
                                    isActive
                                        ? 'bg-brand text-white'
                                        : 'bg-paper-2 text-ink-soft group-hover:text-brand'
                                }`}
                            >
                                <Icon size={16} strokeWidth={2.2} />
                            </span>
                            <span className="flex-1 min-w-0">
                                <span className={`flex items-baseline gap-2 text-sm font-semibold ${isActive ? 'text-ink' : 'text-ink-soft group-hover:text-ink'}`}>
                                    {link.name}
                                    <span className="text-[10px] font-normal text-ink-faint">{link.hindi}</span>
                                </span>
                                <span className="block text-[11px] text-ink-faint truncate">{link.desc}</span>
                            </span>
                            {isActive && <span className="w-1.5 h-1.5 rounded-full bg-brand flex-shrink-0" />}
                        </Link>
                    );
                })}
            </nav>

            {/* Footer controls */}
            <div className="px-4 pb-5 pt-3 space-y-2 border-t border-rule">
                <button
                    onClick={onToggleTheme}
                    className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium text-ink-soft hover:bg-card hover:text-ink border border-transparent hover:border-rule transition-all"
                    aria-label="Toggle theme"
                >
                    <span className="w-8 h-8 rounded-lg bg-paper-2 flex items-center justify-center">
                        {isDark ? <Moon size={15} className="text-haldi" /> : <Sun size={15} className="text-haldi" />}
                    </span>
                    {isDark ? 'Lamplight Mode' : 'Daylight Mode'}
                </button>

                {isAuthenticated ? (
                    <button
                        onClick={onLogout}
                        disabled={loggingOut}
                        className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium text-danger hover:bg-danger/5 border border-transparent hover:border-danger/20 transition-all"
                    >
                        <span className="w-8 h-8 rounded-lg bg-danger/10 flex items-center justify-center">
                            <LogOut size={15} />
                        </span>
                        {loggingOut ? 'Signing out…' : 'Sign Out'}
                    </button>
                ) : (
                    <Link
                        href="/login"
                        className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium text-brand hover:bg-brand/5 border border-transparent hover:border-brand/20 transition-all"
                    >
                        <span className="w-8 h-8 rounded-lg bg-brand/10 flex items-center justify-center">
                            <LogIn size={15} />
                        </span>
                        Sign In
                    </Link>
                )}
            </div>
        </div>
    );
}

export default function Sidebar({ children }: { children?: React.ReactNode }) {
    const [isDark, setIsDark] = useState(false);
    const [mobileOpen, setMobileOpen] = useState(false);
    const [loggingOut, setLoggingOut] = useState(false);
    const pathname = usePathname();
    const { isAuthenticated, logout } = useAuth();

    const applyTheme = (dark: boolean) => {
        document.documentElement.classList.toggle('dark', dark);
        setIsDark(dark);
    };

    const closeDrawer = () => setMobileOpen(false);

    // Apply the stored theme after mount (avoids SSR hydration mismatch).
    useEffect(() => {
        const storedTheme = localStorage.getItem('theme');
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        applyTheme(storedTheme === 'dark' || (!storedTheme && prefersDark));
    }, []);

    // Close mobile drawer on route change.
    useEffect(() => {
        closeDrawer();
    }, [pathname]);

    const toggleTheme = () => {
        const dark = !document.documentElement.classList.contains('dark');
        localStorage.setItem('theme', dark ? 'dark' : 'light');
        applyTheme(dark);
    };

    const handleLogout = async () => {
        setLoggingOut(true);
        try {
            await logout(); // revokes the refresh session server-side
        } finally {
            window.location.href = '/login';
        }
    };

    return (
        <>
            {/* Desktop sidebar */}
            <aside className="hidden lg:flex fixed inset-y-0 left-0 w-64 flex-col bg-paper-2/70 border-r border-rule z-40">
                <NavContent isDark={isDark} isAuthenticated={isAuthenticated} loggingOut={loggingOut}
                            onToggleTheme={toggleTheme} onLogout={handleLogout} />
            </aside>

            {/* Mobile top bar */}
            <div className="lg:hidden fixed top-0 inset-x-0 z-40 bg-paper-2/90 backdrop-blur-md border-b border-rule">
                <div className="flex items-center justify-between px-4 h-14">
                    <Link href="/home" className="flex items-center gap-2">
                        <div className="w-8 h-8 rounded-lg bg-brand flex items-center justify-center rotate-[-3deg]">
                            <BookOpen size={16} className="text-white" />
                        </div>
                        <span className="font-display text-xl font-semibold text-ink">Verity</span>
                    </Link>
                    <button
                        onClick={() => setMobileOpen(!mobileOpen)}
                        className="p-2 rounded-lg text-ink-soft hover:bg-card border border-transparent hover:border-rule"
                        aria-label="Open menu"
                        aria-expanded={mobileOpen}
                    >
                        {mobileOpen ? <X size={20} /> : <Menu size={20} />}
                    </button>
                </div>
            </div>

            {/* Mobile drawer */}
            {mobileOpen && (
                <div className="lg:hidden fixed inset-0 z-50">
                    <div className="absolute inset-0 bg-ink/40 backdrop-blur-sm" onClick={closeDrawer} />
                    <div className="absolute left-0 top-0 bottom-0 w-72 bg-paper-2 border-r border-rule shadow-2xl">
                        <NavContent isDark={isDark} isAuthenticated={isAuthenticated} loggingOut={loggingOut}
                                    onToggleTheme={toggleTheme} onLogout={handleLogout} />
                    </div>
                </div>
            )}

            {/* Content column (offset for the sidebar / mobile bar) */}
            <div className="flex-1 flex flex-col min-w-0 lg:pl-64">
                <main className="flex-grow w-full max-w-5xl mx-auto px-4 sm:px-6 lg:px-10 py-8 sm:py-10 pb-24 lg:pb-12">
                    {children}
                </main>
                <footer className="py-6 text-center">
                    <div className="tear-line max-w-xs mx-auto mb-4" />
                    <p className="text-xs text-ink-faint tracking-wide">
                        © 2026 Verity · Your Digital Munshi · Made for India&apos;s MSMEs
                    </p>
                </footer>
            </div>

            {/* Spacer for mobile top bar */}
            <div className="lg:hidden h-14" />
        </>
    );
}
