import api, { csrfHeaderName, readCsrfCookie, requestRefresh, setAccessToken } from "./client";
import type { LoginRequest, LoginResponse, UserProfile } from "../types/auth";

export const login = async (credentials: LoginRequest): Promise<LoginResponse> => {
  const { data } = await api.post<LoginResponse>("/auth/login", credentials);
  setAccessToken(data.access_token);
  return data;
};

export const register = async (data: {
  name: string;
  email: string;
  password: string;
}): Promise<UserProfile> => {
  const response = await api.post<UserProfile>("/auth/register", data);
  return response.data;
};

export const getCurrentUser = async (): Promise<UserProfile> => {
  const { data } = await api.get<UserProfile>("/auth/me");
  return data;
};

export const updateCurrentUser = async (name: string): Promise<UserProfile> => {
  const { data } = await api.patch<UserProfile>("/auth/me", { name });
  return data;
};

export const refresh = async (): Promise<LoginResponse> => {
  return requestRefresh();
};

export const logout = async (): Promise<void> => {
  const csrf = readCsrfCookie();
  try {
    if (!csrf) throw new Error("CSRF cookie is missing; server logout could not be verified.");
    await api.post("/auth/logout", {}, { headers: { [csrfHeaderName]: csrf } });
  } finally {
    setAccessToken(null);
  }
};

export const changePassword = async (current_password: string, new_password: string): Promise<void> => {
  await api.post("/auth/password", { current_password, new_password });
};
