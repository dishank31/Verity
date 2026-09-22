import Link from 'next/link';
import { BookOpen } from 'lucide-react';

export default function NotFound() {
    return (
        <div className="min-h-[60vh] flex items-center justify-center px-4">
            <div className="card p-10 sm:p-14 text-center max-w-md fade-up">
                <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-brand-soft mb-5 -rotate-3">
                    <BookOpen size={26} className="text-brand" />
                </div>
                <h1 className="font-display text-3xl font-semibold text-ink mb-2">
                    This page isn&apos;t in the books
                </h1>
                <p className="text-sm text-ink-soft leading-relaxed mb-7">
                    The page you&apos;re looking for doesn&apos;t exist — but your business records are all safe.
                </p>
                <Link
                    href="/home"
                    className="inline-flex items-center gap-2 bg-brand hover:bg-brand-strong text-white text-sm font-semibold px-6 py-3 rounded-xl shadow-md shadow-brand/20 transition-all"
                >
                    Go to my briefing
                </Link>
            </div>
        </div>
    );
}
