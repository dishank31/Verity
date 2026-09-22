"use client";

import React from "react";
import { usePathname } from "next/navigation";
import Sidebar from "./Sidebar";

/**
 * App chrome wrapper — the marketing landing page renders its own
 * navigation, so the app sidebar only appears on product routes.
 */
export default function AppShell({ children }: { children: React.ReactNode }) {
    const pathname = usePathname();
    const isLanding = pathname === "/";
    if (isLanding) {
        // The landing page owns its full-width layout; the flex-row app
        // wrapper would otherwise shrink it to content width.
        return <div className="flex-1 min-w-0 w-full">{children}</div>;
    }
    return <Sidebar>{children}</Sidebar>;
}
