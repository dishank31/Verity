import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

/**
 * Auth token storage.
 *
 * The access token is kept ONLY in memory (never localStorage / sessionStorage /
 * IndexedDB) so it cannot be exfiltrated by XSS. The refresh token lives in an
 * HttpOnly cookie set by the backend and is never readable from JS.
 *
 * On a hard reload the in-memory token is gone, so we restore the session by
 * calling /auth/refresh (which uses the HttpOnly cookie) once on startup.
 */

let accessToken: string | null = null;

export function getAccessToken(): string | null {
    return accessToken;
}

export function setAccessToken(token: string | null): void {
    accessToken = token;
}

export const API = axios.create({
    baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
    timeout: 15000,
    withCredentials: true, // send the HttpOnly refresh cookie
    headers: {
        "Content-Type": "application/json",
        "ngrok-skip-browser-warning": "1",
    },
});

// Attach the in-memory access token to every request.
API.interceptors.request.use((config) => {
    if (accessToken) {
        config.headers.Authorization = `Bearer ${accessToken}`;
    }
    return config;
});

// ---- Single-flight refresh interceptor ----
// Endpoints that must never be retried after a 401 (they ARE the auth flow).
const NO_RETRY_PATHS = ["/auth/login", "/auth/register", "/auth/refresh"];

let refreshPromise: Promise<string | null> | null = null;

async function performRefresh(): Promise<string | null> {
    try {
        const resp = await axios.post(
            `${API.defaults.baseURL}/auth/refresh`,
            {},
            { withCredentials: true }
        );
        const token: string = resp.data.access_token;
        setAccessToken(token);
        return token;
    } catch {
        setAccessToken(null);
        return null;
    }
}

function singleFlightRefresh(): Promise<string | null> {
    if (!refreshPromise) {
        refreshPromise = performRefresh().finally(() => {
            refreshPromise = null;
        });
    }
    return refreshPromise;
}

function isNoRetry(url?: string): boolean {
    if (!url) return false;
    return NO_RETRY_PATHS.some((p) => url.includes(p));
}

API.interceptors.response.use(
    (response) => response,
    async (error: AxiosError) => {
        const original = error.config as
            | (InternalAxiosRequestConfig & { _retried?: boolean })
            | undefined;

        const status = error.response?.status;

        // Only attempt a refresh for 401s on retryable requests, once.
        if (
            status === 401 &&
            original &&
            !original._retried &&
            !isNoRetry(original.url)
        ) {
            original._retried = true;
            const newToken = await singleFlightRefresh();
            if (newToken) {
                original.headers = original.headers || {};
                original.headers.Authorization = `Bearer ${newToken}`;
                return API(original);
            }
            // Refresh failed -> clear auth and redirect to login.
            setAccessToken(null);
            if (typeof window !== "undefined") {
                window.location.href = "/login";
            }
        }

        return Promise.reject(error);
    }
);

/**
 * Restore the session on app load by exchanging the HttpOnly refresh cookie
 * for a fresh in-memory access token. Returns the auth payload or null.
 */
export async function restoreSession(): Promise<{
    access_token: string;
    user: { email: string; phone?: string; is_verified: boolean };
    business: {
        id: number;
        business_uid: string;
        name: string;
        owner_name?: string | null;
        business_type?: string | null;
        industry?: string | null;
        city?: string | null;
        state?: string | null;
        verification_status: string;
    };
} | null> {
    try {
        const resp = await axios.post(
            `${API.defaults.baseURL}/auth/refresh`,
            {},
            { withCredentials: true }
        );
        setAccessToken(resp.data.access_token);
        return resp.data;
    } catch {
        setAccessToken(null);
        return null;
    }
}

export async function logout(): Promise<void> {
    try {
        await API.post("/auth/logout");
    } finally {
        setAccessToken(null);
    }
}
