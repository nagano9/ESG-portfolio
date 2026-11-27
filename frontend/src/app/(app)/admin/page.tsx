"use client";
import { useState } from "react";
import { ActionTitle, StatusPill } from "@/components/ds";
import { useDialog } from "@/components/Dialog";
import { RecordModal } from "@/components/RecordModal";
import { Async, Button, DataTable, Field, Modal, Notice, Panel, Tabs } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { compact, fmt } from "@/lib/format";
import { ROLE_LABEL, type AuditEntry, type Period, type Role, type User } from "@/lib/types";

const ACTION: Record<string, string> = { create: "Tambah", update: "Ubah", delete: "Hapus", import: "Impor", export: "Ekspor", login: "Masuk", lock: "Kunci", unlock: "Buka kunci", request: "Ajukan", approve: "Setujui", reject: "Tolak", cancel: "Batalkan", lockout: "Akun dikunci" };
const ENTITY: Record<string, string> = { project: "Proyek", jvc: "JVC", production: "Produksi", financial: "Finansial", emission_factor: "Faktor emisi", scope_assumption: "Asumsi scope", risk_assessment: "Penilaian risiko", esg_checklist: "Checklist ESG", user: "Pengguna", report: "Laporan", projects: "Impor proyek", attachment: "Lampiran", exchange_rate: "Kurs", governance: "Tata kelola", change_request: "Pengajuan", workbook: "Pengisian awal", target: "Target", jvc_financial: "Investor JVC", esg_metric: "Metrik S dan G", reporting_period: "Periode pelaporan" };
const ROLE_NOTE: Record<Role, string> = {
  admin: "Akses penuh, termasuk pengguna dan audit log",
  portfolio_manager: "Mengelola proyek, JVC, produksi, finansial, dan impor data",
  esg_analyst: "Mengelola faktor emisi, asumsi scope, risiko, dan checklist ESG",
  viewer: "Hanya membaca dan mengunduh laporan",
};

function UserForm({ user, onClose, onSaved }: { user?: User; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ email: user?.email ?? "", full_name: user?.full_name ?? "", role: user?.role ?? ("viewer" as Role), password: "", is_active: user?.is_active ?? true });
  const [error, setError] = useState<string | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!user && f.password.length < 8) return setError("Kata sandi minimal 8 karakter");
    if (user && f.password && f.password.length < 8) return setError("Kata sandi baru minimal 8 karakter");
    try {
      if (user) await api.send("PUT", `/api/users/${user.id}`, { full_name: f.full_name, role: f.role, is_active: f.is_active, ...(f.password ? { password: f.password } : {}) });
      else await api.send("POST", "/api/users", { email: f.email, full_name: f.full_name, role: f.role, password: f.password });
      onSaved();
    } catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); }
  }
  return (
    <Modal title={user ? "Ubah Pengguna" : "Tambah Pengguna"} onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-4">
        {error && <Notice tone="error">{error}</Notice>}
        <Field label="Email"><input className="control" type="email" disabled={Boolean(user)} value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label="Nama lengkap"><input className="control" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
        <Field label="Peran" hint={ROLE_NOTE[f.role]}>
          <select className="control" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value as Role })}>
            {(Object.keys(ROLE_LABEL) as Role[]).map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
          </select>
        </Field>
        <Field label={user ? "Kata sandi baru" : "Kata sandi"} hint={user ? "Kosongkan bila tidak diganti" : "Minimal 8 karakter"}>
          <input className="control" type="password" autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
        </Field>
        {user && (
          <label className="flex items-center gap-2.5 text-[14px] text-navy">
            <input type="checkbox" className="size-4 accent-[var(--navy)]" checked={f.is_active} onChange={(e) => setF({ ...f, is_active: e.target.checked })} /> Akun aktif
          </label>
        )}
        <div className="flex justify-end gap-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary">Simpan</Button></div>
      </form>
    </Modal>
  );
}

function Periods() {
  const state = useApi<{ periods: Period[] }>("/api/periods");
  const [msg, setMsg] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const ask = useDialog();
  async function act(p: Period) {
    const note = await ask(p.locked
      ? { title: `Buka Kunci Periode ${p.year}`, message: "Angka terlapor tahun ini akan dihitung ulang dari data dan faktor emisi terkini.", reason: "required", minLength: 10, reasonLabel: "Alasan membuka kunci", confirmLabel: "Buka kunci" }
      : { title: `Kunci Periode ${p.year}`, message: "Angka emisi dibekukan dan data tahun ini tidak dapat diubah sampai kunci dibuka.", reason: "optional", reasonLabel: "Catatan, mis. dasar pelaporan", confirmLabel: "Kunci periode" });
    if (note === null) return;
    try {
      await api.send("POST", `/api/periods/${p.year}/${p.locked ? "unlock" : "lock"}`, { note });
      setMsg({ tone: "success", text: `Periode ${p.year} ${p.locked ? "dibuka" : "dikunci"}.` });
      await state.reload();
    } catch (e) { setMsg({ tone: "error", text: e instanceof Error ? e.message : "Gagal" }); }
  }
  return (
    <Panel unit="Mengunci periode membekukan angka emisi terlapor dan menolak perubahan produksi, target, data investor, dan metrik tahun itu">
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <Async state={state}>
        {(d) => (
          <DataTable<Period> rows={d.periods} rowKey={(p) => p.year} empty="Belum ada tahun dengan data produksi" columns={[
            { key: "y", label: "Tahun", render: (p) => <strong>{p.year}</strong> },
            { key: "g", label: "Produksi (GWh)", num: true, render: (p) => fmt(p.gwh, 1) },
            { key: "e", label: "Emisi dihindari (tCO₂e)", num: true, render: (p) => compact(p.avoided_tco2e) },
            { key: "f", label: "Faktor emisi", render: (p) => <StatusPill tone={p.unverified_factors ? "act" : "ok"}>{p.unverified_factors ? "Belum diverifikasi" : "Terverifikasi"}</StatusPill> },
            { key: "s", label: "Status", render: (p) => (p.locked ? <><StatusPill tone="ok">Terkunci</StatusPill><div className="mt-1 text-[12px] text-navy-75">{p.locked_by} · {new Date(p.locked_at!).toLocaleDateString("id-ID")}{p.note ? ` · ${p.note}` : ""}</div></> : <StatusPill tone="watch">Terbuka</StatusPill>) },
            { key: "a", label: "", render: (p) => <div className="text-right"><Button small disabled={!p.locked && p.unverified_factors} title={!p.locked && p.unverified_factors ? "Verifikasi faktor emisi terlebih dahulu" : undefined} onClick={() => act(p)}>{p.locked ? "Buka kunci" : "Kunci periode"}</Button></div> },
          ]} />
        )}
      </Async>
    </Panel>
  );
}

function Rates() {
  const state = useApi<{ id: number; year: number; usd_idr: number; source_ref: string }[]>("/api/exchange-rates");
  const [edit, setEdit] = useState<Record<string, unknown> | null>(null);
  return (
    <Panel unit="Kurs rata-rata tahunan USD/IDR; dipakai mengonversi pendapatan PPA berdenominasi Rupiah" actions={<Button small variant="primary" onClick={() => setEdit({ year: new Date().getFullYear() })}>Isi Kurs</Button>}>
      <Async state={state}>
        {(rows) => (
          <DataTable rows={rows} rowKey={(r) => r.id} empty="Belum ada kurs" columns={[
            { key: "y", label: "Tahun", render: (r) => <strong>{r.year}</strong> },
            { key: "r", label: "Rp per USD", num: true, render: (r) => fmt(r.usd_idr, 0) },
            { key: "s", label: "Sumber", render: (r) => <span className="text-[13px] text-navy-75">{r.source_ref || "–"}</span> },
            { key: "x", label: "", render: (r) => <div className="text-right"><Button small variant="quiet" onClick={() => setEdit(r)}>Ubah</Button></div> },
          ]} />
        )}
      </Async>
      {edit && <RecordModal title="Kurs USD/IDR" endpoint="/api/exchange-rates" initial={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void state.reload(); }}
        fields={[{ key: "year", label: "Tahun", required: true, integer: true }, { key: "usd_idr", label: "Rp per USD", required: true, hint: "Kurs rata-rata tahun itu" }, { key: "source_ref", label: "Sumber", hint: "Mis. kurs tengah BI rata-rata tahunan", type: "text", wide: true }]} />}
    </Panel>
  );
}

export default function AdminPage() {
  const { isAdmin } = useAuth();
  const [tab, setTab] = useState<"users" | "periods" | "rates" | "audit">("users");
  const users = useApi<User[]>(isAdmin ? "/api/users" : null);
  const audit = useApi<AuditEntry[]>(isAdmin && tab === "audit" ? "/api/audit-logs?limit=300" : null);
  const [edit, setEdit] = useState<User | "new" | null>(null);
  const [hideLogin, setHideLogin] = useState(true);
  if (!isAdmin) return <><ActionTitle eyebrow="Data">Pengguna dan Audit</ActionTitle><Notice>Halaman ini hanya tersedia untuk peran Admin.</Notice></>;
  return (
    <>
      <ActionTitle eyebrow="Data" actions={tab === "users" && <Button variant="primary" onClick={() => setEdit("new")}>Tambah Pengguna</Button>}>Pengguna dan Audit</ActionTitle>
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "users", label: "Pengguna" }, { id: "periods", label: "Periode Pelaporan" }, { id: "rates", label: "Kurs" }, { id: "audit", label: "Audit Log" }]} />
      {tab === "users" ? (
        <Panel>
          <Async state={users}>
            {(rows) => (
              <DataTable<User> rows={rows} rowKey={(u) => u.id} columns={[
                { key: "n", label: "Nama", sortValue: (u) => u.full_name, render: (u) => <strong>{u.full_name}</strong> },
                { key: "e", label: "Email", sortValue: (u) => u.email, render: (u) => u.email },
                { key: "r", label: "Peran", sortValue: (u) => u.role, render: (u) => <>{ROLE_LABEL[u.role]}<div className="text-[12px] text-navy-75">{ROLE_NOTE[u.role]}</div></> },
                { key: "a", label: "Status", render: (u) => <StatusPill tone={u.is_active ? "ok" : "act"}>{u.is_active ? "Aktif" : "Nonaktif"}</StatusPill> },
                { key: "x", label: "", render: (u) => <div className="text-right"><Button small variant="quiet" onClick={() => setEdit(u)}>Ubah</Button></div> },
              ]} />
            )}
          </Async>
        </Panel>
      ) : tab === "periods" ? <Periods /> : tab === "rates" ? <Rates /> : (
        <Panel unit="300 entri terbaru; setiap perubahan data penting mencatat pelaku, waktu, dan nilai sebelum-sesudah" actions={
          <label className="flex items-center gap-2 text-[13px] text-navy"><input type="checkbox" className="size-4 accent-[var(--navy)]" checked={hideLogin} onChange={(e) => setHideLogin(e.target.checked)} /> Sembunyikan entri masuk</label>}>
          <Async state={audit}>
            {(rows) => (
              <DataTable<AuditEntry> rows={rows.filter((r) => !hideLogin || r.action !== "login")} rowKey={(r) => r.id} empty="Belum ada entri audit" columns={[
                { key: "t", label: "Waktu", sortValue: (r) => r.timestamp, render: (r) => <span className="num whitespace-nowrap text-[14px]">{new Date(r.timestamp).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" })}</span> },
                { key: "u", label: "Pengguna", sortValue: (r) => r.user_email, render: (r) => <span className="text-[14px]">{r.user_email}</span> },
                { key: "a", label: "Tindakan", sortValue: (r) => r.action, render: (r) => ACTION[r.action] ?? r.action },
                { key: "e", label: "Objek", sortValue: (r) => r.entity, render: (r) => <>{ENTITY[r.entity] ?? r.entity}<div className="text-[13px] text-navy-75">{r.summary}</div></> },
                { key: "c", label: "Perubahan", render: (r) => (
                  <div className="num grid gap-0.5 text-[13px] leading-snug text-navy-75">
                    {r.changes ? Object.entries(r.changes).slice(0, 6).map(([k, v]) => (
                      <div key={k}>{v && typeof v === "object" && "ke" in v ? <>{k}: {String(v.dari ?? "–")} → <strong className="text-navy">{String(v.ke ?? "–")}</strong></> : k}</div>
                    )) : "–"}
                  </div>
                ) },
              ]} />
            )}
          </Async>
        </Panel>
      )}
      {edit && <UserForm user={edit === "new" ? undefined : edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void users.reload(); }} />}
    </>
  );
}
