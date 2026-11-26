import axios, { type InternalAxiosRequestConfig } from "axios";

let accessToken: string | null = null;
let refreshInFlight: Promise<{ access_token: string; token_type: string; expires_in: number }> | null = null;

declare module "axios" {
  interface InternalAxiosRequestConfig {
    _expensePilotRetried?: boolean;
  }
}

export const setAccessToken = (token: string | null): void => {
  accessToken = token;
};

export const csrfHeaderName = import.meta.env.VITE_CSRF_HEADER_NAME || "X-CSRF-Token";

export const readCsrfCookie = (): string | undefined => {
  const name = import.meta.env.VITE_CSRF_COOKIE_NAME || "expensepilot_csrf";
  const entry = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(`${name}=`));
  if (!entry) return undefined;
  const value = entry.slice(name.length + 1);
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
};

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api/v1",
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

export const requestRefresh = (): Promise<{ access_token: string; token_type: string; expires_in: number }> => {
  const csrf = readCsrfCookie();
  if (!csrf) return Promise.reject(new Error("The refresh session is unavailable."));
  if (!refreshInFlight) {
    refreshInFlight = axios
      .post<{ access_token: string; token_type: string; expires_in: number }>(
        `${api.defaults.baseURL}/auth/refresh`,
        {},
        { withCredentials: true, headers: { [csrfHeaderName]: csrf } },
      )
      .then(({ data }) => {
        setAccessToken(data.access_token);
        return data;
      })
      .finally(() => {
        refreshInFlight = null;
      });
  }
  return refreshInFlight;
};

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});

const isAuthEndpoint = (url = ""): boolean =>
  /\/auth\/(login|register|refresh|logout)(?:\?|$)/.test(url);

api.interceptors.response.use(undefined, async (error: unknown) => {
  if (!axios.isAxiosError(error)) return Promise.reject(error);
  const request = error.config as InternalAxiosRequestConfig | undefined;
  if (error.response?.status !== 401 || !request || isAuthEndpoint(request.url)) {
    return Promise.reject(error);
  }
  if (request._expensePilotRetried) {
    setAccessToken(null);
    window.dispatchEvent(new CustomEvent("expensepilot:session-expired"));
    return Promise.reject(error);
  }

  request._expensePilotRetried = true;
  try {
    const refreshed = await requestRefresh();
    request.headers.Authorization = `Bearer ${refreshed.access_token}`;
    return await api(request);
  } catch (refreshError) {
    setAccessToken(null);
    window.dispatchEvent(new CustomEvent("expensepilot:session-expired"));
    return Promise.reject(refreshError);
  }
});

export default api;
