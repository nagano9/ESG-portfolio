"use client";
import { useState } from "react";
import { ActionTitle, ColumnChart, DirectBarChart, EmptyDataState, MetricTiles, SourceFooter } from "@/components/ds";
import { useDialog } from "@/components/Dialog";
import { Async, Button, DataTable, Field, Modal, Notice, Panel, YearSelect, toNum } from "@/components/ui";
import { api, exportCsv, pendingMessage, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { MONTHS, fmt, pct, period } from "@/lib/format";
import type { Project, ProductionRecord } from "@/lib/types";

interface Trend {
  years: number[]; selected_year: number | null; annual: { year: number; gwh: number }[]; monthly: { month: number; gwh: number | null }[];
  by_project: { project_id: number; project_name: string; capacity_mw: number; gwh: number; capacity_factor: number; months_reported: number; revenue_usd_million: number | null; revenue_idr_billion: number | null; tariff_currency: string | null; availability_pct: number | null; target_availability_pct: number | null }[];
  usd_idr: number | null; revenue_usd_million: number; revenue_missing: string[];
}
interface Completeness {
  year: number; missing_total: number; without_source_total: number; completeness_pct: number | null;
  rows: { project_id: number; project_name: string; missing: number; reported: number; cells: { month: number; state: "reported" | "missing" | "annual" | "not_due"; gwh: number | null; has_source: boolean | null }[] }[];
}

function ProductionForm({ projects, onClose, onSaved }: { projects: Project[]; onClose: () => void; onSaved: (msg: string) => void }) {
  const now = new Date();
  const [f, setF] = useState({ project_id: "", period_year: String(now.getFullYear()), period_month: String(now.getMonth() + 1), gwh: "", availability_pct: "", source_ref: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const p = projects.find((x) => String(x.id) === f.project_id);
  const gwh = toNum(f.gwh);
  const hours = Number(f.period_month) === 0 ? (new Date(Number(f.period_year), 1, 29).getDate() === 29 ? 8784 : 8760) : new Date(Number(f.period_year), Number(f.period_month), 0).getDate() * 24;
  const cf = p && gwh !== null && !Number.isNaN(gwh) ? (gwh * 1000) / (p.capacity_mw * hours) : null;
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!p) return setError("Pilih proyek");
    if (gwh === null || Number.isNaN(gwh) || gwh < 0) return setError("Produksi harus berupa angka tidak negatif");
    const av = toNum(f.availability_pct);
    if (av !== null && (Number.isNaN(av) || av < 0 || av > 100)) return setError("Availability harus antara 0 dan 100");
    if (!f.source_ref.trim()) return setError("Cantumkan sumber dokumen agar angka ini dapat ditelusuri");
    setBusy(true);
    try {
      const r = await api.send<ProductionRecord>("POST", "/api/production", { project_id: p.id, period_year: Number(f.period_year), period_month: Number(f.period_month), gwh, availability_pct: toNum(f.availability_pct), source_ref: f.source_ref.trim() });
      onSaved(pendingMessage(r) ?? `Produksi ${p.name} ${period(r.period_year, r.period_month)} tersimpan: ${fmt(r.gwh, 3)} GWh, capacity factor ${pct(r.capacity_factor)}.`);
    } catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); setBusy(false); }
  }
  return (
    <Modal title="Input Produksi" onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Notice tone="error">{error}</Notice></div>}
        <Field label="Proyek" className="sm:col-span-2">
          <select className="control" value={f.project_id} onChange={(e) => setF({ ...f, project_id: e.target.value })}>
            <option value="">Pilih proyek…</option>
            {projects.map((x) => <option key={x.id} value={x.id}>{x.name} ({fmt(x.capacity_mw, 0)} MW)</option>)}
          </select>
        </Field>
        <Field label="Tahun"><input className="control" inputMode="numeric" value={f.period_year} onChange={(e) => setF({ ...f, period_year: e.target.value })} /></Field>
        <Field label="Periode">
          <select className="control" value={f.period_month} onChange={(e) => setF({ ...f, period_month: e.target.value })}>
            <option value="0">Tahunan (satu angka per tahun)</option>
            {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
          </select>
        </Field>
        <Field label="Produksi (GWh)" className="sm:col-span-2" hint="Periode yang sudah ada akan diperbarui. Bila data bulanan tersedia, angka tahunan diabaikan dalam agregasi.">
          <input className="control" inputMode="decimal" value={f.gwh} onChange={(e) => setF({ ...f, gwh: e.target.value })} />
        </Field>
        <Field label="Availability (%)" hint="Opsional, 0 sampai 100"><input className="control" inputMode="decimal" value={f.availability_pct} onChange={(e) => setF({ ...f, availability_pct: e.target.value })} /></Field>
        <Field label="Sumber dokumen" hint="Nama berkas atau halaman laporan operasi"><input className="control" value={f.source_ref} onChange={(e) => setF({ ...f, source_ref: e.target.value })} /></Field>
        <div className="sm:col-span-2">
          <Notice tone={cf !== null && cf > 1 ? "error" : "info"}>
            {cf === null ? "Capacity factor dihitung otomatis: produksi (MWh) ÷ (kapasitas × jam dalam periode)."
              : cf > 1 ? `Capacity factor ${pct(cf)} melampaui 100%. Periksa satuan (GWh) dan periode.`
              : `Capacity factor: ${fmt((gwh ?? 0) * 1000, 0)} MWh ÷ (${fmt(p!.capacity_mw, 1)} MW × ${fmt(hours)} jam) = ${pct(cf)}`}
          </Notice>
        </div>
        <div className="flex justify-end gap-2 sm:col-span-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary" disabled={busy || (cf !== null && cf > 1)}>Simpan</Button></div>
      </form>
    </Modal>
  );
}

export default function ProductionPage() {
  const { canPortfolio } = useAuth();
  const [year, setYear] = useState<number | null>(null);
  const [projectId, setProjectId] = useState("");
  const qs = new URLSearchParams({ ...(year ? { year: String(year) } : {}), ...(projectId ? { project_id: projectId } : {}) }).toString();
  const trend = useApi<Trend>(`/api/production/trend?${qs}`);
  const y = trend.data?.selected_year ?? null;
  const records = useApi<ProductionRecord[]>(y ? `/api/production?year=${y}${projectId ? `&project_id=${projectId}` : ""}` : null);
  const projects = useApi<Project[]>("/api/projects");
  const comp = useApi<Completeness>(y ? `/api/production-completeness?year=${y}` : null);
  const [adding, setAdding] = useState(false);
  const [msg, setMsg] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const reload = () => { void trend.reload(); void records.reload(); void comp.reload(); };

  const ask = useDialog();
  async function remove(r: ProductionRecord) {
    if ((await ask({ title: "Hapus Catatan Produksi", message: `Hapus catatan produksi ${r.project_name} ${period(r.period_year, r.period_month)}?`, confirmLabel: "Hapus" })) === null) return;
    try { const res = await api.send("DELETE", `/api/production/${r.id}`); setMsg({ tone: "success", text: pendingMessage(res) ?? "Catatan produksi dihapus." }); reload(); }
    catch (e) { setMsg({ tone: "error", text: e instanceof Error ? e.message : "Gagal menghapus" }); }
  }

  return (
    <>
      <ActionTitle eyebrow="Produksi dan Kinerja" actions={<>
        <label className="flex items-center gap-2 text-[13px] font-semibold text-navy">Proyek
          <select className="control !h-9 !w-auto max-w-56" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
            <option value="">Seluruh portofolio</option>
            {(projects.data ?? []).filter((p) => p.status === "Operation").map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>
        {trend.data && <YearSelect years={trend.data.years} value={y} onChange={setYear} />}
        {canPortfolio && <Button variant="primary" onClick={() => setAdding(true)}>Input Produksi</Button>}
      </>}>Produksi Energi</ActionTitle>
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <Async state={trend}>
        {(t) => {
          if (!t.years.length) return <EmptyDataState label="Belum ada data produksi" reason="Tambahkan data melalui Input Produksi atau Impor Data." />;
          const total = t.by_project.reduce((a, r) => a + r.gwh, 0);
          const mw = t.by_project.reduce((a, r) => a + r.capacity_mw, 0);
          const wcf = mw ? t.by_project.reduce((a, r) => a + r.capacity_factor * r.capacity_mw, 0) / mw : null;
          const months = t.monthly.filter((m) => m.gwh !== null).length;
          return (
            <>
              <MetricTiles tiles={[
                { label: `Produksi ${y}`, value: fmt(total, 1), unit: "GWh", highlight: true, note: months && months < 12 ? `${months} dari 12 bulan tercatat` : "Setahun penuh" },
                { label: "Capacity factor rata-rata", value: wcf === null ? "–" : fmt(wcf * 100, 1), unit: "%", note: "Tertimbang kapasitas, atas periode tercatat" },
                { label: "Kapasitas berproduksi", value: fmt(mw, 0), unit: "MW", note: `${t.by_project.length} proyek` },
                { label: `Estimasi pendapatan PPA ${y}`, value: fmt(t.revenue_usd_million, 1), unit: "USD juta", note: t.revenue_missing.length ? `Tidak termasuk ${t.revenue_missing.join(", ")} (tarif atau kurs belum diisi)` : `Produksi × tarif PPA${t.usd_idr ? ` · kurs ${fmt(t.usd_idr)}` : ""}` },
              ]} />
              <div className="mt-5 grid gap-5 xl:grid-cols-2">
                <Panel title={`Profil Bulanan ${y}`}>
                  {months ? <ColumnChart unit="Produksi (GWh), basis 100% proyek" columns={t.monthly.map((m) => ({ label: MONTHS[m.month - 1], value: m.gwh, display: m.gwh === null ? undefined : fmt(m.gwh, 1) }))} />
                    : <EmptyDataState label="Tidak ada data bulanan" reason="Tahun ini hanya memiliki catatan tahunan." />}
                </Panel>
                <Panel title="Tren Tahunan">
                  <ColumnChart unit="Produksi (GWh), basis 100% proyek" columns={t.annual.map((a) => ({ label: String(a.year), value: a.gwh, display: fmt(a.gwh, 0), highlight: a.year === y }))} />
                </Panel>
              </div>
              <Panel title={`Kinerja per Proyek ${y}`} className="mt-5">
                <DirectBarChart unit="Produksi (GWh) · capacity factor atas periode tercatat" labelWidth={220}
                  rows={t.by_project.map((r, i) => ({ label: r.project_name, value: r.gwh, display: `${fmt(r.gwh, 1)} GWh · CF ${pct(r.capacity_factor)}${r.availability_pct === null ? "" : ` · avail. ${fmt(r.availability_pct, 1)}%`}`, highlight: i === 0 }))} />
                <SourceFooter note="Capacity factor = produksi (MWh) ÷ (kapasitas terpasang (MW) × jam dalam periode tercatat). Untuk PLTS, kapasitas memakai MWac." />
              </Panel>
            </>
          );
        }}
      </Async>
      {y && comp.data && comp.data.rows.length > 0 && (
        <Panel title={`Kelengkapan Laporan Bulanan ${y}`} className="mt-5" unit={`${comp.data.completeness_pct === null ? "–" : fmt(comp.data.completeness_pct, 0)}% bulan jatuh tempo sudah dilaporkan · ${comp.data.missing_total} belum masuk · ${comp.data.without_source_total} tanpa sumber dokumen`}>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-[13px]">
              <thead><tr style={{ borderBottom: "var(--rule-table)" }}>
                <th className="px-2 py-2 text-left text-[14px] font-bold text-navy">Proyek</th>
                {MONTHS.map((m) => <th key={m} className="px-1 py-2 text-center font-bold text-navy">{m}</th>)}
              </tr></thead>
              <tbody>
                {comp.data.rows.map((r) => (
                  <tr key={r.project_id} className="border-b border-line">
                    <td className="whitespace-nowrap px-2 py-2 text-[14px] font-bold text-navy">{r.project_name}</td>
                    {r.cells.map((c) => (
                      <td key={c.month} className="p-1 text-center">
                        <div title={c.state === "reported" ? `${fmt(c.gwh, 2)} GWh${c.has_source ? "" : " · tanpa sumber dokumen"}` : c.state === "missing" ? "Belum dilaporkan" : c.state === "annual" ? "Hanya angka tahunan" : "Belum jatuh tempo"}
                          className={`num mx-auto grid h-7 min-w-9 place-items-center font-bold ${c.state === "reported" ? "bg-signal-tint text-navy" : c.state === "missing" ? "bg-status-act text-white" : c.state === "annual" ? "bg-paper text-navy" : "text-navy-25"}`}>
                          {c.state === "reported" ? (c.has_source ? "▲" : "●") : c.state === "missing" ? "▼" : c.state === "annual" ? "T" : "·"}
                        </div>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <SourceFooter note="▲ dilaporkan dengan sumber dokumen · ● dilaporkan tanpa sumber dokumen · ▼ belum dilaporkan · T hanya angka tahunan · titik: belum jatuh tempo. Sebuah bulan jatuh tempo setelah bulan itu berakhir dan proyek sudah COD." />
        </Panel>
      )}
      {y && (
        <Panel title={`Catatan Produksi ${y}`} className="mt-5" actions={records.data && records.data.length > 0 && (
          <Button small onClick={() => exportCsv(`produksi-${y}.csv`, ["proyek", "tahun", "bulan", "gwh", "capacity_factor", "availability_pct", "sumber_dokumen"], records.data!.map((r) => [r.project_name, r.period_year, r.period_month, r.gwh, r.capacity_factor, r.availability_pct, r.source_ref]))}>Ekspor CSV</Button>
        )}>
          <Async state={records}>
            {(rows) => (
              <DataTable<ProductionRecord> rows={rows} rowKey={(r) => r.id} empty="Belum ada catatan produksi" columns={[
                { key: "p", label: "Proyek", sortValue: (r) => r.project_name, render: (r) => r.project_name },
                { key: "per", label: "Periode", sortValue: (r) => r.period_year * 100 + r.period_month, render: (r) => period(r.period_year, r.period_month) },
                { key: "gwh", label: "Produksi (GWh)", num: true, sortValue: (r) => r.gwh, render: (r) => fmt(r.gwh, 3) },
                { key: "cf", label: "Capacity factor", num: true, sortValue: (r) => r.capacity_factor, render: (r) => pct(r.capacity_factor) },
                { key: "av", label: "Availability", num: true, sortValue: (r) => r.availability_pct, render: (r) => (r.availability_pct === null ? "–" : `${fmt(r.availability_pct, 1)}%`) },
                { key: "src", label: "Sumber", render: (r) => (r.source_ref ? <span className="text-[13px] text-navy-75">{r.source_ref}</span> : <span className="text-[13px] font-bold text-navy">▼ belum ada</span>) },
                ...(canPortfolio ? [{ key: "a", label: "", render: (r: ProductionRecord) => <div className="text-right"><Button small variant="quiet" onClick={() => remove(r)}>Hapus</Button></div> }] : []),
              ]} />
            )}
          </Async>
        </Panel>
      )}
      {adding && <ProductionForm projects={(projects.data ?? []).filter((p) => p.status === "Operation")} onClose={() => setAdding(false)} onSaved={(text) => { setAdding(false); setMsg({ tone: "success", text }); reload(); }} />}
    </>
  );
}
