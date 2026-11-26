import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import * as authApi from "../api/auth";
import { setAccessToken } from "../api/client";
import type { LoginRequest, UserProfile } from "../types/auth";
import { AuthContext, type AuthContextValue } from "./authContextValue";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const queryClient = useQueryClient();

  const clearLocalSession = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  const reloadProfile = useCallback(async () => {
    const profile = await authApi.getCurrentUser();
    setUser(profile);
    return profile;
  }, []);

  useEffect(() => {
    let active = true;
    const onExpired = () => {
      if (active) clearLocalSession();
    };
    window.addEventListener("expensepilot:session-expired", onExpired);
    void (async () => {
      try {
        await authApi.refresh();
        const profile = await authApi.getCurrentUser();
        if (active) setUser(profile);
      } catch {
        if (active) clearLocalSession();
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
      window.removeEventListener("expensepilot:session-expired", onExpired);
    };
  }, [clearLocalSession]);

  const signIn = useCallback(async (credentials: LoginRequest) => {
    clearLocalSession();
    await authApi.login(credentials);
    await reloadProfile();
  }, [clearLocalSession, reloadProfile]);

  const signUp = useCallback(async (data: { name: string; email: string; password: string }) => {
    clearLocalSession();
    await authApi.register(data);
    await authApi.login({ email: data.email, password: data.password });
    await reloadProfile();
  }, [clearLocalSession, reloadProfile]);

  const signOut = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      clearLocalSession();
    }
  }, [clearLocalSession]);

  const updateName = useCallback(async (name: string) => {
    const profile = await authApi.updateCurrentUser(name);
    setUser(profile);
    return profile;
  }, []);

  const completePasswordChange = useCallback(async (currentPassword: string, newPassword: string) => {
    await authApi.changePassword(currentPassword, newPassword);
    clearLocalSession();
  }, [clearLocalSession]);

  const value = useMemo<AuthContextValue>(() => ({
    user, loading, signIn, signUp, signOut, updateName, reloadProfile, completePasswordChange,
  }), [user, loading, signIn, signUp, signOut, updateName, reloadProfile, completePasswordChange]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
