import axios from "axios";

interface ApiErrorBody {
  message?: string;
  detail?: string;
  error_code?: string;
}

export function getApiErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError<ApiErrorBody>(error)) {
    const body = error.response?.data;
    if (typeof body?.message === "string") return body.message;
    if (typeof body?.detail === "string") return body.detail;
    if (error.code === "ERR_NETWORK") return "Unable to reach ExpensePilot. Check your connection and try again.";
  }
  return fallback;
}
