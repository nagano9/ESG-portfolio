"use client";
import { createContext, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, getToken, setToken } from "./api";
import type { Role, User } from "./types";

interface AuthState { user: User; logout: () => void; canPortfolio: boolean; canEsg: boolean; isAdmin: boolean; canInvestor: boolean }
const Ctx = createContext<AuthState | null>(null);
const has = (role: Role, ...allowed: Role[]) => allowed.includes(role);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  useEffect(() => {
    if (!getToken()) { router.replace("/login"); return; }
    api.get<User>("/api/auth/me").then(setUser).catch(() => router.replace("/login"));
  }, [router]);
  if (!user) return <div className="grid min-h-dvh place-items-center text-navy-75">Memuat…</div>;
  const logout = () => { setToken(null); router.replace("/login"); };
  return (
    <Ctx.Provider value={{ user, logout, canPortfolio: has(user.role, "admin", "portfolio_manager"), canEsg: has(user.role, "admin", "esg_analyst"), isAdmin: user.role === "admin", canInvestor: Boolean(user.can_view_investor) }}>
      {children}
    </Ctx.Provider>
  );
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth harus dipakai di dalam AuthProvider");
  return v;
}
