"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "./auth";

/**
 * Hook for authenticated business pages.
 *
 * Returns the caller's numeric business id (from the auth token) and a
 * `ready` flag. Redirects to /login when unauthenticated, so pages never
 * need a manual "business id" input — the tenant always comes from the
 * logged-in session, matching how a real deployed site works.
 */
export function useBusiness() {
    const router = useRouter();
    const { business, loading, isAuthenticated } = useAuth();

    useEffect(() => {
        if (!loading && !isAuthenticated) {
            router.replace("/login");
        }
    }, [loading, isAuthenticated, router]);

    return {
        businessId: business?.id ?? null,
        business,
        ready: !loading && isAuthenticated && business != null,
        authLoading: loading,
        isAuthenticated,
    };
}
