import { create } from "zustand";
import { api } from "@/services/api.ts";
import type { User } from "@/types/index.ts";

interface AuthState {
  user: User | null;
  token: string | null;
  loading: boolean;
  initialized: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  hydrate: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: localStorage.getItem("ai_adgms_token"),
  loading: false,
  initialized: false,

  login: async (email, password) => {
    set({ loading: true });
    try {
      const { data } = await api.post("/auth/login", { email, password });
      localStorage.setItem("ai_adgms_token", data.access_token);
      localStorage.setItem("ai_adgms_user", JSON.stringify(data.user));
      set({ user: data.user, token: data.access_token, loading: false, initialized: true });
      return data.user as User;
    } catch (err) {
      set({ loading: false });
      throw err;
    }
  },

  logout: async () => {
    try {
      await api.post("/auth/logout");
    } catch {
      // ignore network error on logout
    }
    localStorage.removeItem("ai_adgms_token");
    localStorage.removeItem("ai_adgms_user");
    set({ user: null, token: null });
  },

  hydrate: async () => {
    const token = localStorage.getItem("ai_adgms_token");
    if (!token) {
      set({ user: null, token: null, initialized: true });
      return;
    }
    try {
      const { data } = await api.get<User>("/auth/me");
      set({ user: data, token, initialized: true });
    } catch {
      localStorage.removeItem("ai_adgms_token");
      localStorage.removeItem("ai_adgms_user");
      set({ user: null, token: null, initialized: true });
    }
  },
}));
