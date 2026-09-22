"use client";

import React, {
    createContext,
    useCallback,
    useContext,
    useEffect,
    useState,
} from "react";
import { API, restoreSession, setAccessToken, logout as apiLogout } from "./api";

export interface AuthUser {
    email: string;
    phone?: string;
    is_verified: boolean;
}

export interface AuthBusiness {
    id: number;
    business_uid: string;
    name: string;
    owner_name?: string | null;
    business_type?: string | null;
    industry?: string | null;
    city?: string | null;
    state?: string | null;
    verification_status: string;
}

interface AuthState {
    user: AuthUser | null;
    business: AuthBusiness | null;
    loading: boolean;
    isAuthenticated: boolean;
    login: (businessId: string, password: string) => Promise<void>;
    logout: () => Promise<void>;
    refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
    const [user, setUser] = useState<AuthUser | null>(null);
    const [business, setBusiness] = useState<AuthBusiness | null>(null);
    const [loading, setLoading] = useState(true);

    // Restore session on mount (uses HttpOnly refresh cookie).
    useEffect(() => {
        let cancelled = false;
        (async () => {
            const data = await restoreSession();
            if (!cancelled && data) {
                setUser(data.user);
                setBusiness(data.business);
            }
            if (!cancelled) setLoading(false);
        })();
        return () => {
            cancelled = true;
        };
    }, []);

    const login = useCallback(async (businessId: string, password: string) => {
        const resp = await API.post("/auth/login", {
            business_id: businessId,
            password,
        });
        setAccessToken(resp.data.access_token);
        setUser(resp.data.user);
        setBusiness(resp.data.business);
    }, []);

    const logout = useCallback(async () => {
        await apiLogout();
        setUser(null);
        setBusiness(null);
    }, []);

    const refreshMe = useCallback(async () => {
        const resp = await API.get("/auth/me");
        setUser(resp.data.user);
        setBusiness(resp.data.business);
    }, []);

    return (
        <AuthContext.Provider
            value={{
                user,
                business,
                loading,
                isAuthenticated: !!user,
                login,
                logout,
                refreshMe,
            }}
        >
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth(): AuthState {
    const ctx = useContext(AuthContext);
    if (!ctx) throw new Error("useAuth must be used within AuthProvider");
    return ctx;
}
