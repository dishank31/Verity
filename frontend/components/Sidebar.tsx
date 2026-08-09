"use client";

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
    Sun, Moon, LayoutDashboard, Lightbulb, Globe, Zap, Presentation,
    BookOpen, LogOut, LogIn, Menu, X
} from 'lucide-react';

const navLinks = [
    { name: 'Dashboard', hindi: 'नकदी', path: '/', icon: LayoutDashboard, desc: 'Cash & overview' },
    { name: 'Insights', hindi: 'सूझ', path: '/insights', icon: Lightbulb, desc: 'AI health check' },
    { name: 'Research', hindi: 'खोज', path: '/research', icon: Globe, desc: 'Market intelligence' },
    { name: 'Reminders', hindi: 'याद', path: '/actions/send-reminder', icon: Zap, desc: 'WhatsApp nudges' },
    { name: 'Pitch Deck', hindi: 'कहानी', path: '/pitchdeck', icon: Presentation, desc: 'Investor story' },
];

const Sidebar: React.FC = () => {
    const [isDark, setIsDark] = useState(false);
    const [isLoggedIn, setIsLoggedIn] = useState(false);
    const [mobileOpen, setMobileOpen] = useState(false);
    const pathname = usePathname();

    useEffect(() => {
        const storedTheme = localStorage.getItem('theme');
        if (storedTheme === 'dark' || (!storedTheme && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
            document.documentElement.classList.add('dark');
            setIsDark(true);
        } else {
            document.documentElement.classList.remove('dark');
            setIsDark(false);
        }
        setIsLoggedIn(!!localStorage.getItem('token'));
    }, []);

    // Close mobile drawer on route change
    useEffect(() => {
        setMobileOpen(false);
    }, [pathname]);

    const toggleTheme = () => {
        if (document.documentElement.classList.contains('dark')) {
            document.documentElement.classList.remove('dark');
            localStorage.setItem('theme', 'light');
            setIsDark(false);
        } else {
            document.documentElement.classList.add('dark');
            localStorage.setItem('theme', 'dark');
            setIsDark(true);
        }
    };

    const handleLogout = () => {
        localStorage.removeItem('token');
        setIsLoggedIn(false);
        window.location.href = '/login';
    };

    const NavContent = () => (
        <div className="flex flex-col h-full">
            {/* Brand */}
            <Link href="/" className="flex items-center gap-3 px-5 pt-6 pb-5 group">
                <div className="relative w-10 h-10 rounded-lg bg-brand flex items-center justify-center shadow-md shadow-brand/30 rotate-[-3deg] group-hover:rotate-0 transition-transform duration-300">
                    <BookOpen size={20} className="text-white" strokeWidth={2.2} />
                </div>
                <div className="leading-tight">
                    <span className="block font-display text-2xl font-semibold tracking-tight text-ink">
                        Verity
                    </span>
                    <span className="block text-[10px] uppercase tracking-[0.18em] text-ink-faint font-semibold">
                        Digital Munshi
                    </span>
                </div>
            </Link>

            <div className="tear-line mx-5" />

            {/* Nav */}
            <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
                {navLinks.map((link) => {
                    const isActive = pathname === link.path;
                    const Icon = link.icon;
                    return (
                        <Link
                            key={link.path}
                            href={link.path}
                            className={`group flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-200 border ${
                                isActive
                                    ? 'bg-card border-rule shadow-sm'
                                    : 'border-transparent hover:bg-card/60 hover:border-rule/60'
                            }`}
                        >
                            <span
                                className={`flex-shrink-0 w-8 h-8 rounded-md flex items-center justify-center transition-colors ${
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
                    onClick={toggleTheme}
                    className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium text-ink-soft hover:bg-card hover:text-ink border border-transparent hover:border-rule transition-all"
                    aria-label="Toggle theme"
                >
                    <span className="w-8 h-8 rounded-md bg-paper-2 flex items-center justify-center">
                        {isDark ? <Moon size={15} className="text-haldi" /> : <Sun size={15} className="text-haldi" />}
                    </span>
                    {isDark ? 'Lamplight Mode' : 'Daylight Mode'}
                </button>

                {isLoggedIn ? (
                    <button
                        onClick={handleLogout}
                        className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium text-brand hover:bg-brand/5 border border-transparent hover:border-brand/20 transition-all"
                    >
                        <span className="w-8 h-8 rounded-md bg-brand/10 flex items-center justify-center">
                            <LogOut size={15} />
                        </span>
                        Sign Out
                    </button>
                ) : (
                    <Link
                        href="/login"
                        className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium text-mehndi hover:bg-mehndi/5 border border-transparent hover:border-mehndi/20 transition-all"
                    >
                        <span className="w-8 h-8 rounded-md bg-mehndi/10 flex items-center justify-center">
                            <LogIn size={15} />
                        </span>
                        Sign In
                    </Link>
                )}
            </div>
        </div>
    );

    return (
        <>
            {/* Desktop sidebar */}
            <aside className="hidden lg:flex fixed inset-y-0 left-0 w-64 flex-col bg-paper-2/70 border-r border-rule z-40">
                <NavContent />
            </aside>

            {/* Mobile top bar */}
            <div className="lg:hidden fixed top-0 inset-x-0 z-40 bg-paper-2/90 backdrop-blur-md border-b border-rule">
                <div className="flex items-center justify-between px-4 h-14">
                    <Link href="/" className="flex items-center gap-2">
                        <div className="w-8 h-8 rounded-lg bg-brand flex items-center justify-center rotate-[-3deg]">
                            <BookOpen size={16} className="text-white" />
                        </div>
                        <span className="font-display text-xl font-semibold text-ink">Verity</span>
                    </Link>
                    <button
                        onClick={() => setMobileOpen(!mobileOpen)}
                        className="p-2 rounded-lg text-ink-soft hover:bg-card border border-transparent hover:border-rule"
                        aria-label="Toggle menu"
                    >
                        {mobileOpen ? <X size={20} /> : <Menu size={20} />}
                    </button>
                </div>
            </div>

            {/* Mobile drawer */}
            {mobileOpen && (
                <div className="lg:hidden fixed inset-0 z-50">
                    <div className="absolute inset-0 bg-ink/40 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
                    <div className="absolute left-0 top-0 bottom-0 w-72 bg-paper-2 border-r border-rule shadow-2xl">
                        <NavContent />
                    </div>
                </div>
            )}

            {/* Spacer for mobile top bar */}
            <div className="lg:hidden h-14" />
        </>
    );
};

export default Sidebar;
