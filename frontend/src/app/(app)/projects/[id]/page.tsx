"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { ActionTitle, ColumnChart, EmptyDataState, MetricTiles, RISK_LABEL, ReturnsSummaryCard, SourceFooter, StatusPill, riskTone, statusTone } from "@/components/ds";
import { Attachments } from "@/components/Attachments";
import { useDialog } from "@/components/Dialog";
import { ProjectForm } from "@/components/ProjectForm";
import { Async, Button, DataTable, Field, Modal, Notice, Panel, YearSelect, toNum } from "@/components/ui";
import { api, pendingMessage, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { MONTHS, compact, fmt, fmtDate, pct } from "@/lib/format";
import { STATUS_LABEL, TECH_LABEL, type EmissionRow, type Financial, type Project, type ProductionRecord } from "@/lib/types";

const FIN_TEXT = "source_ref";
const FIN_FIELDS: [keyof Financial, string][] = [
  ["capex_usd_million", "CAPEX (USD juta)"], ["opex_usd_million_per_year", "OPEX (USD juta/tahun)"], ["project_irr_pct", "IRR proyek (%)"],
  ["equity_irr_pct", "IRR ekuitas (%)"], ["lcoe_usd_cent_kwh", "LCOE (USD sen/kWh)"],
];

function FinancialForm({ projectId, fin, onClose, onSaved }: { projectId: number; fin: Financial | null; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState<Record<string, string>>(Object.fromEntries([...FIN_FIELDS.map(([k]) => [k, fin?.[k] == null ? "" : String(fin[k])]), ["irr_basis", fin?.irr_basis ?? "estimasi"], ["as_of", fin?.as_of ?? ""], ["notes", fin?.notes ?? ""], [FIN_TEXT, fin?.source_ref ?? ""]]));
  const [error, setError] = useState<string | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const nums = Object.fromEntries(FIN_FIELDS.map(([k]) => [k, toNum(f[k])]));
    if (Object.values(nums).some((v) => v !== null && Number.isNaN(v))) return setError("Isian angka tidak valid");
    try { await api.send("PUT", `/api/projects/${projectId}/financial`, { ...nums, irr_basis: f.irr_basis, as_of: f.as_of || null, notes: f.notes, source_ref: f[FIN_TEXT] }); onSaved(); }
    catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); }
  }
  return (
    <Modal title="Ubah Ringkasan Finansial" onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Notice tone="error">{error}</Notice></div>}
        {FIN_FIELDS.map(([k, label]) => (
          <Field key={k} label={label}><input className="control" inputMode="decimal" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></Field>
        ))}
        <Field label="Basis IRR">
          <select className="control" value={f.irr_basis} onChange={(e) => setF({ ...f, irr_basis: e.target.value })}><option value="estimasi">Estimasi</option><option value="aktual">Aktual</option></select>
        </Field>
        <Field label="Per tanggal"><input className="control" type="date" value={f.as_of} onChange={(e) => setF({ ...f, as_of: e.target.value })} /></Field>
        <Field label="Catatan" className="sm:col-span-2"><textarea className="control" rows={2} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
        <Field label="Sumber dokumen" hint="Nama dan versi model finansial atau memo investasi" className="sm:col-span-2"><input className="control" value={f[FIN_TEXT]} onChange={(e) => setF({ ...f, [FIN_TEXT]: e.target.value })} /></Field>
        <div className="flex justify-end gap-2 sm:col-span-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary">Simpan</Button></div>
      </form>
    </Modal>
  );
}

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { canPortfolio } = useAuth();
  const project = useApi<Project>(`/api/projects/${id}`);
  const fin = useApi<Financial | null>(`/api/projects/${id}/financial`);
  const prod = useApi<ProductionRecord[]>(`/api/production?project_id=${id}`);
  const emis = useApi<EmissionRow[]>(`/api/emissions/rows?project_id=${id}`);
  const risk = useApi<{ level: string; score: number; assessed_on: string }[]>(`/api/risk/assessments?project_id=${id}`);
  const [year, setYear] = useState<number | null>(null);
  const [modal, setModal] = useState<"edit" | "fin" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const history = useApi<{ id: number; recorded_at: string; recorded_by: string; values: Record<string, number | string | null> }[]>(`/api/projects/${id}/financial/history`);

  const ask = useDialog();
  async function remove(p: Project) {
    if ((await ask({ title: "Hapus Proyek", message: `Hapus ${p.name} beserta seluruh data produksi, finansial, dan risikonya? Penghapusan harus disetujui pengguna lain. Untuk proyek yang dilepas atau dihentikan, ubah statusnya menjadi Diarsipkan agar riwayatnya tetap ada.`, confirmLabel: "Ajukan penghapusan" })) === null) return;
    try {
      const pending = pendingMessage(await api.send("DELETE", `/api/projects/${p.id}`));
      if (pending) setInfo(`Penghapusan ${p.name}: ${pending}`); else router.push("/projects");
    }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal menghapus"); }
  }

  return (
    <Async state={project}>
      {(p) => {
        const records = prod.data ?? [];
        const rows = emis.data ?? [];
        const years = [...new Set(records.map((r) => r.period_year))].sort();
        const y = year ?? years[years.length - 1] ?? null;
        const monthly = records.filter((r) => r.period_year === y && r.period_month > 0);
        const yearRow = rows.find((r) => r.year === y);
        const f = fin.data;
        const latestRisk = risk.data?.[0];
        return (
          <>
            <div className="no-print mb-3 text-[14px]"><Link href="/projects">← Semua proyek</Link></div>
            <ActionTitle eyebrow={p.jvc_name} actions={canPortfolio && <><Button onClick={() => setModal("edit")}>Ubah</Button><Button onClick={() => remove(p)}>Hapus</Button></>}>
              {p.name}
            </ActionTitle>
            {error && <div className="mb-4"><Notice tone="error">{error}</Notice></div>}
            {info && <div className="mb-4"><Notice tone="success">{info}</Notice></div>}
            <MetricTiles tiles={[
              { label: "Kapasitas terpasang", value: fmt(p.capacity_mw, 1), unit: "MW", note: `${TECH_LABEL[p.technology] ?? p.technology}` },
              { label: "Porsi ekuitas PLN NR", value: fmt(p.equity_share_pct, 0), unit: "%", note: `Setara ${fmt(p.net_capacity_mw, 1)} MW` },
              { label: `Produksi ${y ?? ""}`, value: fmt(yearRow?.gwh, 1), unit: "GWh", note: yearRow ? `${monthly.length || 12} bulan tercatat` : "Belum ada produksi" },
              { label: "Emisi dihindari kumulatif", value: rows.length ? compact(rows.reduce((a, r) => a + r.avoided_tco2e, 0)) : "–", unit: "tCO₂e", highlight: true, note: rows.length ? `${rows[0].year}–${rows[rows.length - 1].year}, basis 100% proyek` : "Belum beroperasi" },
            ]} />
            <div className="mt-5 grid gap-5 xl:grid-cols-2">
              <Panel title="Profil Proyek">
                <dl className="grid grid-cols-[minmax(130px,auto)_1fr] gap-x-6 text-[15px]">
                  {([
                    ["Status", <StatusPill key="s" tone={statusTone(p.status)}>{STATUS_LABEL[p.status]}</StatusPill>],
                    ["Lokasi", `${p.regency ? `${p.regency}, ` : ""}${p.province}`],
                    ["Koordinat", p.latitude !== null ? `${fmt(p.latitude, 3)}; ${fmt(p.longitude, 3)}` : "–"],
                    ["Tanggal COD", `${fmtDate(p.cod_date)}${p.cod_date && p.status !== "Operation" ? " (rencana)" : ""}`],
                    ["Tarif PPA", p.ppa_tariff_usd_cent_kwh !== null ? `USD ${fmt(p.ppa_tariff_usd_cent_kwh, 2)} sen/kWh` : p.ppa_tariff_idr_kwh !== null ? `Rp ${fmt(p.ppa_tariff_idr_kwh, 0)}/kWh` : "–"],
                    ["Sumber dokumen", p.source_ref || "Belum dicantumkan"],
                    ["Sistem grid", p.grid_system],
                    ["Kategori L&S", p.es_category ? `Kategori ${p.es_category}` : "Belum ditetapkan"],
                    ["Risiko fisik iklim", latestRisk ? <span key="r" className="flex flex-wrap items-center gap-2"><StatusPill tone={riskTone(latestRisk.level)}>{RISK_LABEL[latestRisk.level]}</StatusPill><span className="text-[13px] text-navy-75">skor {fmt(latestRisk.score, 2)} · {fmtDate(latestRisk.assessed_on)}</span></span> : "Belum dinilai"],
                  ] as [string, React.ReactNode][]).map(([k, v]) => (
                    <div key={k} className="col-span-2 grid grid-cols-subgrid border-b border-line py-2.5"><dt className="text-navy-75">{k}</dt><dd className="font-semibold text-navy">{v}</dd></div>
                  ))}
                </dl>
                <div className="mt-4 text-[14px]"><Link href="/risk">Kelola risiko dan checklist ESG →</Link></div>
              </Panel>
              <Panel title="Ringkasan Finansial" unit={f ? `IRR ${f.irr_basis}${f.as_of ? ` · per ${fmtDate(f.as_of)}` : ""}` : undefined} actions={canPortfolio && <Button small onClick={() => setModal("fin")}>Ubah</Button>}>
                {f ? (
                  <>
                    <ReturnsSummaryCard metrics={[
                      { label: "IRR proyek", value: f.project_irr_pct !== null ? `${fmt(f.project_irr_pct, 1)}%` : "–", note: f.irr_basis === "aktual" ? "Aktual" : "Estimasi", highlight: true },
                      { label: "IRR ekuitas", value: f.equity_irr_pct !== null ? `${fmt(f.equity_irr_pct, 1)}%` : "–", note: f.irr_basis === "aktual" ? "Aktual" : "Estimasi" },
                      { label: "LCOE", value: fmt(f.lcoe_usd_cent_kwh, 2), note: "USD sen/kWh" },
                      { label: "CAPEX", value: fmt(f.capex_usd_million, 1), note: `USD juta${f.capex_usd_million ? ` · ${fmt(f.capex_usd_million / p.capacity_mw, 2)} per MW` : ""}` },
                      { label: "OPEX", value: fmt(f.opex_usd_million_per_year, 2), note: "USD juta per tahun" },
                    ]} />
                    <SourceFooter source={f.source_ref || "Belum dicantumkan"} note={`Ringkasan, bukan simulasi. ${f.notes}`} />
                    {history.data && history.data.length > 0 && (
                      <details className="mt-4">
                        <summary className="dim cursor-pointer text-[14px] font-semibold text-signal-ink">Riwayat perubahan ({history.data.length})</summary>
                        <div className="mt-3">
                          <DataTable rows={history.data} rowKey={(h) => h.id} columns={[
                            { key: "t", label: "Berlaku sampai", render: (h) => <span className="num text-[14px]">{fmtDate(h.recorded_at)}</span> },
                            { key: "u", label: "Diubah oleh", render: (h) => <span className="text-[14px]">{h.recorded_by}</span> },
                            { key: "irr", label: "IRR proyek / ekuitas", num: true, render: (h) => `${fmt(h.values.project_irr_pct as number | null, 1)}% / ${fmt(h.values.equity_irr_pct as number | null, 1)}%` },
                            { key: "l", label: "LCOE", num: true, render: (h) => fmt(h.values.lcoe_usd_cent_kwh as number | null, 2) },
                            { key: "c", label: "CAPEX / OPEX", num: true, render: (h) => `${fmt(h.values.capex_usd_million as number | null, 1)} / ${fmt(h.values.opex_usd_million_per_year as number | null, 2)}` },
                          ]} />
                        </div>
                      </details>
                    )}
                  </>
                ) : <EmptyDataState label="Data finansial belum diisi" reason="CAPEX, OPEX, IRR dan LCOE diisi manual oleh Portfolio Manager." />}
              </Panel>
            </div>
            <Panel title="Produksi Bulanan" className="mt-5" unit={y ? `Produksi (GWh) · capacity factor ${y}: ${pct(monthly.length ? monthly.reduce((a, r) => a + r.gwh, 0) * 1000 / (p.capacity_mw * monthly.reduce((a, r) => a + new Date(r.period_year, r.period_month, 0).getDate() * 24, 0)) : null)}` : undefined}
              actions={years.length > 0 && <YearSelect years={years} value={y} onChange={setYear} />}>
              {monthly.length ? (
                <ColumnChart columns={MONTHS.map((m, i) => { const r = monthly.find((x) => x.period_month === i + 1); return { label: m, value: r ? r.gwh : null, display: r ? fmt(r.gwh, 1) : undefined }; })} />
              ) : <EmptyDataState label="Belum ada data produksi bulanan" reason={p.status === "Operation" ? "Tambahkan data di menu Produksi atau melalui Impor Data." : "Proyek belum beroperasi."} />}
            </Panel>
            {rows.length > 0 && (
              <Panel title="Emisi Dihindari per Tahun" className="mt-5" unit="tCO₂e, basis 100% proyek">
                <DataTable<EmissionRow> rows={rows} rowKey={(r) => r.year} columns={[
                  { key: "y", label: "Tahun", render: (r) => r.year },
                  { key: "gwh", label: "Produksi (GWh)", num: true, render: (r) => fmt(r.gwh, 1) },
                  { key: "ef", label: "Faktor emisi (tCO₂/MWh)", num: true, render: (r) => `${fmt(r.factor, 3)} · ${r.factor_grid} ${r.factor_year ?? ""}` },
                  { key: "av", label: "Emisi dihindari", num: true, render: (r) => <strong>{fmt(r.avoided_tco2e)}</strong> },
                  { key: "eq", label: `Porsi ekuitas (${fmt(p.equity_share_pct, 0)}%)`, num: true, render: (r) => fmt(r.avoided_equity_tco2e) },
                  { key: "net", label: "Dihindari bersih", num: true, render: (r) => fmt(r.net_avoided_tco2e) },
                ]} />
                <SourceFooter source={<>Perhitungan sesuai <Link href="/emissions/methodology">Metodologi</Link>.</>} />
              </Panel>
            )}
            <div className="mt-5"><Attachments entity="project" entityId={p.id} /></div>
            {modal === "edit" && <ProjectForm project={p} onClose={() => setModal(null)} onPending={(m) => { setModal(null); setInfo(m); }} onSaved={() => { setModal(null); void project.reload(); void prod.reload(); void emis.reload(); }} />}
            {modal === "fin" && <FinancialForm projectId={p.id} fin={f ?? null} onClose={() => setModal(null)} onSaved={() => { setModal(null); void fin.reload(); void history.reload(); }} />}
          </>
        );
      }}
    </Async>
  );
}
