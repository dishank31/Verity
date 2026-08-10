import React from 'react';
import type { Metadata } from 'next';
import { Fraunces, Inter } from 'next/font/google';
import Sidebar from '../components/Sidebar';
import { AuthProvider } from '../lib/auth';
import "./globals.css";

const fraunces = Fraunces({
  subsets: ['latin'],
  variable: '--font-display',
  display: 'swap',
});

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-sans',
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'Verity — Your Digital Munshi',
  description: 'AI-powered financial ledger & intelligence for Indian MSMEs.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning className={`${fraunces.variable} ${inter.variable}`}>
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </head>
      <body suppressHydrationWarning className="bg-paper text-ink transition-colors duration-300">
        <AuthProvider>
        <div className="paper-grain min-h-screen font-sans">
          <div className="flex min-h-screen">
            <Sidebar />
            <div className="flex-1 flex flex-col min-w-0 lg:pl-64">
              <main className="flex-grow w-full max-w-5xl mx-auto px-4 sm:px-6 lg:px-10 py-8 sm:py-10 pb-24 lg:pb-12">
                {children}
              </main>
              <footer className="py-6 text-center">
                <div className="tear-line max-w-xs mx-auto mb-4" />
                <p className="text-xs text-ink-faint tracking-wide">
                  © 2026 Verity · Your Digital Munshi · Made for India's MSMEs
                </p>
              </footer>
            </div>
          </div>
        </div>
        </AuthProvider>
      </body>
    </html>
  );
}
