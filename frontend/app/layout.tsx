import React from 'react';
import type { Metadata } from 'next';
import { Fraunces, Inter } from 'next/font/google';
import AppShell from '../components/AppShell';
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
  description: 'The simple digital business companion for Indian MSMEs. Your accounts, bills and money — understood.',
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
              <AppShell>{children}</AppShell>
            </div>
          </div>
        </AuthProvider>
      </body>
    </html>
  );
}
