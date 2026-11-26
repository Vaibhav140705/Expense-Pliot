import { createContext } from "react";
import type { LoginRequest, UserProfile } from "../types/auth";

export interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  signIn: (credentials: LoginRequest) => Promise<void>;
  signUp: (data: { name: string; email: string; password: string }) => Promise<void>;
  signOut: () => Promise<void>;
  updateName: (name: string) => Promise<UserProfile>;
  reloadProfile: () => Promise<UserProfile>;
  completePasswordChange: (currentPassword: string, newPassword: string) => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
