"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, setToken, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ROLE_LABEL } from "@/lib/types";
import { BrandLogo } from "./ds";
import { Button, Field, Modal, Notice } from "./ui";

const NAV: { group: string; items: { href: string; label: string; admin?: boolean; editor?: boolean; staff?: boolean; investor?: boolean }[] }[] = [
  { group: "Portofolio", items: [
    { href: "/", label: "Dashboard" },
    { href: "/projects", label: "Proyek" },
    { href: "/jvcs", label: "JVC" },
    { href: "/production", label: "Produksi" },
    { href: "/performance", label: "Target vs Aktual" },
    { href: "/financials", label: "Finansial Proyek" },
    { href: "/investor", label: "Investor (JVC)", investor: true },
  ] },
  { group: "ESG", items: [
    { href: "/emissions", label: "Emisi Dihindari" },
    { href: "/emissions/methodology", label: "Metodologi" },
    { href: "/esg-metrics", label: "Metrik Sosial dan Tata Kelola" },
    { href: "/risk", label: "Risiko Iklim dan ESG" },
    { href: "/reports", label: "Laporan ESG" },
  ] },
  { group: "Data", items: [
    { href: "/approvals", label: "Persetujuan", staff: true },
    { href: "/import", label: "Impor Data", editor: true },
    { href: "/admin", label: "Pengguna dan Audit", admin: true },
  ] },
];

function PasswordModal({ onClose }: { onClose: () => void }) {
  const [f, setF] = useState({ current_password: "", new_password: "", repeat: "" });
  const [msg, setMsg] = useState<{ tone: "error" | "success"; text: string } | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (f.new_password.length < 8) return setMsg({ tone: "error", text: "Kata sandi baru minimal 8 karakter" });
    if (f.new_password !== f.repeat) return setMsg({ tone: "error", text: "Ulangi kata sandi baru dengan benar" });
    try {
      const r = await api.send<{ access_token: string }>("POST", "/api/auth/change-password", { current_password: f.current_password, new_password: f.new_password });
      setToken(r.access_token);
      setMsg({ tone: "success", text: "Kata sandi diganti. Sesi di perangkat lain telah diakhiri." });
    }
    catch (err) { setMsg({ tone: "error", text: err instanceof Error ? err.message : "Gagal mengganti kata sandi" }); }
  }
  return (
    <Modal title="Ganti Kata Sandi" onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-4">
        {msg && <Notice tone={msg.tone}>{msg.text}</Notice>}
        <Field label="Kata sandi saat ini"><input className="control" type="password" autoComplete="current-password" value={f.current_password} onChange={(e) => setF({ ...f, current_password: e.target.value })} /></Field>
        <Field label="Kata sandi baru" hint="Minimal 8 karakter"><input className="control" type="password" autoComplete="new-password" value={f.new_password} onChange={(e) => setF({ ...f, new_password: e.target.value })} /></Field>
        <Field label="Ulangi kata sandi baru"><input className="control" type="password" autoComplete="new-password" value={f.repeat} onChange={(e) => setF({ ...f, repeat: e.target.value })} /></Field>
        <div className="flex justify-end gap-2"><Button onClick={onClose}>Tutup</Button><Button type="submit" variant="primary" disabled={msg?.tone === "success"}>Ganti</Button></div>
      </form>
    </Modal>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const { user, logout, isAdmin, canPortfolio, canInvestor } = useAuth();
  const [open, setOpen] = useState(false);
  const [pw, setPw] = useState(false);
  const approvals = useApi<{ pending_for_me: number }>(user.role === "viewer" ? null : "/api/approvals");
  const reloadApprovals = approvals.reload;
  useEffect(() => { void reloadApprovals(); }, [path, reloadApprovals]);
  const waiting = approvals.data?.pending_for_me ?? 0;
  const all = NAV.flatMap((g) => g.items.map((i) => i.href));
  // tautan aktif = awalan terpanjang yang cocok ("/emissions/methodology" menang atas "/emissions")
  const active = all.filter((h) => (h === "/" ? path === "/" : path === h || path.startsWith(h + "/"))).sort((a, b) => b.length - a.length)[0];

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[248px_1fr]">
      {/* Bidang navy: sinyalnya kuning (aturan satu sinyal design system) */}
      <aside className="no-print text-white lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto" style={{ background: "var(--gradient-navy)" }}>
        <div className="flex items-center justify-between gap-4 px-5 py-4 lg:block lg:px-6 lg:pb-2 lg:pt-7">
          <Link href="/" aria-label="Dashboard"><BrandLogo tone="white" width={176} /></Link>
          <button className="dim border border-white/40 px-3 py-1.5 text-[13px] font-semibold lg:hidden" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
            {open ? "Tutup" : "Menu"}
          </button>
        </div>
        <nav className={`${open ? "block" : "hidden"} px-3 pb-6 lg:block`} aria-label="Navigasi utama">
          <div className="hidden px-3 pb-1 pt-3 text-[13px] text-navy-25 lg:block">Green Portfolio</div>
          {NAV.map((g) => {
            const items = g.items.filter((i) => (!i.admin || isAdmin) && (!i.editor || canPortfolio) && (!i.staff || user.role !== "viewer") && (!i.investor || canInvestor));
            if (!items.length) return null;
            return (
              <div key={g.group} className="mt-5">
                <div className="px-3 pb-1.5 text-[11px] font-semibold uppercase text-navy-25" style={{ letterSpacing: "var(--ls-eyebrow)" }}>{g.group}</div>
                {items.map((i) => (
                  <Link key={i.href} href={i.href} onClick={() => setOpen(false)} aria-current={active === i.href ? "page" : undefined}
                    className={`dim block border-l-[3px] px-3 py-2 text-[15px] !text-white !no-underline ${active === i.href ? "border-yellow bg-white/10 font-bold" : "border-transparent"}`}>
                    {i.label}
                    {i.href === "/approvals" && waiting > 0 && <span className="num ml-2 bg-yellow px-1.5 py-0.5 text-[12px] font-bold text-navy">{waiting}</span>}
                  </Link>
                ))}
              </div>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-h-dvh min-w-0 flex-col">
        <div className="no-print flex flex-wrap items-center justify-end gap-x-4 gap-y-2 border-b border-line px-4 py-2.5 sm:px-8">
          <div className="text-right leading-tight">
            <div className="text-[14px] font-bold text-navy">{user.full_name}</div>
            <div className="text-[12px] text-navy-75">{ROLE_LABEL[user.role]}</div>
          </div>
          <Button small onClick={() => setPw(true)}>Kata sandi</Button>
          <Button small onClick={logout}>Keluar</Button>
        </div>
        <main className="mx-auto w-full max-w-[1320px] flex-1 px-4 py-7 sm:px-8">{children}</main>
        {pw && <PasswordModal onClose={() => setPw(false)} />}
        <footer className="no-print">
          <div className="px-4 pb-2 text-right text-navy-75 sm:px-8" style={{ font: "var(--type-footer)" }}>www.ptplnnr.com</div>
          {/* Gradien energi sebagai pita, tidak pernah sebagai latar teks */}
          <div style={{ height: 6, background: "var(--gradient-energy)" }} />
        </footer>
      </div>
    </div>
  );
}
