"use client";

export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
    return (
        <div className="min-h-[60vh] flex items-center justify-center px-4">
            <div className="card p-10 sm:p-14 text-center max-w-md">
                <h1 className="font-display text-3xl font-semibold text-ink mb-2">
                    Something went wrong
                </h1>
                <p className="text-sm text-ink-soft leading-relaxed mb-7">
                    Your records are safe. This was just a hiccup — please try again.
                </p>
                <button
                    onClick={reset}
                    className="inline-flex items-center gap-2 bg-brand hover:bg-brand-strong text-white text-sm font-semibold px-6 py-3 rounded-xl shadow-md shadow-brand/20 transition-all"
                >
                    Try again
                </button>
            </div>
        </div>
    );
}
