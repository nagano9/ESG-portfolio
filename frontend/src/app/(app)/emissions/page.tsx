"use client";
import Link from "next/link";
import { useState } from "react";
import { ActionTitle, CarbonImpactStat, ColumnChart, DirectBarChart, EmptyDataState, MetricTiles, SourceFooter, StatusPill } from "@/components/ds";
import { useDialog } from "@/components/Dialog";
import { Async, Button, DataTable, Field, Modal, Notice, Panel, Tabs, YearSelect, toNum } from "@/components/ui";
import { api, exportCsv, pendingMessage, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { compact, fmt } from "@/lib/format";
import { TECH_LABEL, type EmissionFactor, type EmissionRow, type EmissionSummary, type ScopeAssumption } from "@/lib/types";

function FactorForm({ factor, onClose, onSaved }: { factor?: EmissionFactor; onClose: () => void; onSaved: (pending: string | null) => void }) {
  const [f, setF] = useState({ grid_system: factor?.grid_system ?? "", year: String(factor?.year ?? new Date().getFullYear() - 1), factor: factor ? String(factor.factor_tco2_per_mwh).replace(".", ",") : "", source: factor?.source ?? "", is_verified: factor?.is_verified ?? false });
  const [error, setError] = useState<string | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const v = toNum(f.factor);
    if (f.grid_system.trim().length < 2) return setError("Nama sistem ketenagalistrikan wajib diisi");
    if (v === null || Number.isNaN(v) || v < 0 || v > 2.5) return setError("Faktor emisi harus antara 0 dan 2,5 tCO₂/MWh");
    if (f.is_verified && f.source.trim().length < 10) return setError("Faktor yang ditandai terverifikasi wajib mencantumkan sumber resminya");
    try {
      onSaved(pendingMessage(await api.send(factor ? "PUT" : "POST", factor ? `/api/emission-factors/${factor.id}` : "/api/emission-factors", { grid_system: f.grid_system.trim(), year: Number(f.year), factor_tco2_per_mwh: v, source: f.source.trim(), is_verified: f.is_verified })));
    } catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); }
  }
  return (
    <Modal title={factor ? "Ubah Faktor Emisi" : "Tambah Faktor Emisi"} onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Notice tone="error">{error}</Notice></div>}
        <Field label="Sistem ketenagalistrikan" hint="Contoh: Jamali, Sumatera, Nasional"><input className="control" value={f.grid_system} onChange={(e) => setF({ ...f, grid_system: e.target.value })} /></Field>
        <Field label="Tahun faktor"><input className="control" inputMode="numeric" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} /></Field>
        <Field label="Faktor emisi (tCO₂/MWh)" className="sm:col-span-2"><input className="control" inputMode="decimal" value={f.factor} onChange={(e) => setF({ ...f, factor: e.target.value })} /></Field>
        <Field label="Sumber" hint="Nama dokumen, penerbit, tahun, dan halaman" className="sm:col-span-2"><textarea className="control" rows={3} value={f.source} onChange={(e) => setF({ ...f, source: e.target.value })} /></Field>
        <label className="flex items-start gap-2.5 text-[14px] text-navy sm:col-span-2">
          <input type="checkbox" className="mt-1 size-4 accent-[var(--navy)]" checked={f.is_verified} onChange={(e) => setF({ ...f, is_verified: e.target.checked })} />
          <span>Sudah diverifikasi terhadap publikasi resmi Ditjen Ketenagalistrikan Kementerian ESDM</span>
        </label>
        <div className="flex justify-end gap-2 sm:col-span-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary">Simpan</Button></div>
      </form>
    </Modal>
  );
}

function ScopeForm({ scope, onClose, onSaved }: { scope: ScopeAssumption; onClose: () => void; onSaved: (pending: string | null) => void }) {
  const [f, setF] = useState({ s1: String(scope.scope1_tco2e_per_gwh), aux: String(scope.aux_import_pct), s3: String(scope.scope3_tco2e_per_gwh), note: scope.note });
  const [error, setError] = useState<string | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const [s1, aux, s3] = [toNum(f.s1), toNum(f.aux), toNum(f.s3)];
    if ([s1, aux, s3].some((v) => v === null || Number.isNaN(v) || v < 0)) return setError("Seluruh asumsi harus berupa angka tidak negatif");
    try { onSaved(pendingMessage(await api.send("PUT", `/api/scope-assumptions/${scope.id}`, { scope1_tco2e_per_gwh: s1, aux_import_pct: aux, scope3_tco2e_per_gwh: s3, note: f.note }))); }
    catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); }
  }
  return (
    <Modal title={`Asumsi Emisi Proyek · ${TECH_LABEL[scope.technology] ?? scope.technology}`} onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-4">
        {error && <Notice tone="error">{error}</Notice>}
        <Field label="Scope 1 (tCO₂e per GWh)" hint="BBM kendaraan operasional, genset, emisi langsung lain"><input className="control" inputMode="decimal" value={f.s1} onChange={(e) => setF({ ...f, s1: e.target.value })} /></Field>
        <Field label="Impor listrik pemakaian sendiri (% produksi)" hint="Dasar Scope 2: listrik yang dibeli dari grid"><input className="control" inputMode="decimal" value={f.aux} onChange={(e) => setF({ ...f, aux: e.target.value })} /></Field>
        <Field label="Scope 3 (tCO₂e per GWh)" hint="Proksi siklus hidup rantai pasok"><input className="control" inputMode="decimal" value={f.s3} onChange={(e) => setF({ ...f, s3: e.target.value })} /></Field>
        <Field label="Catatan dan sumber"><textarea className="control" rows={3} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></Field>
        <div className="flex justify-end gap-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary">Simpan</Button></div>
      </form>
    </Modal>
  );
}

function Config({ onChanged }: { onChanged: () => void }) {
  const { canEsg } = useAuth();
  const factors = useApi<EmissionFactor[]>("/api/emission-factors");
  const scopes = useApi<ScopeAssumption[]>("/api/scope-assumptions");
  const [edit, setEdit] = useState<EmissionFactor | "new" | null>(null);
  const [scope, setScope] = useState<ScopeAssumption | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const done = (pending: string | null = null) => { setEdit(null); setScope(null); setInfo(pending); void factors.reload(); void scopes.reload(); onChanged(); };
  const ask = useDialog();
  async function remove(f: EmissionFactor) {
    if ((await ask({ title: "Hapus Faktor Emisi", message: `Hapus faktor emisi ${f.grid_system} ${f.year}? Perhitungan emisi akan memakai faktor lain yang tersedia.`, confirmLabel: "Hapus" })) === null) return;
    try { done(pendingMessage(await api.send("DELETE", `/api/emission-factors/${f.id}`))); } catch (e) { setError(e instanceof Error ? e.message : "Gagal menghapus"); }
  }
  return (
    <div className="grid gap-5">
      {error && <Notice tone="error">{error}</Notice>}
      {info && <Notice tone="success">{info} Lihat menu <Link href="/approvals">Persetujuan</Link>.</Notice>}
      {!canEsg && <Notice>Hanya peran ESG Analyst dan Admin yang dapat mengubah faktor emisi dan asumsi.</Notice>}
      <Panel title="Faktor Emisi Grid" unit="tCO₂/MWh per sistem ketenagalistrikan dan tahun" actions={canEsg && <Button small variant="primary" onClick={() => setEdit("new")}>Tambah Faktor</Button>}>
        <Async state={factors}>
          {(rows) => (
            <DataTable<EmissionFactor> rows={rows} rowKey={(f) => f.id} empty="Belum ada faktor emisi" columns={[
              { key: "g", label: "Sistem", sortValue: (f) => f.grid_system, render: (f) => <strong>{f.grid_system}</strong> },
              { key: "y", label: "Tahun", num: true, sortValue: (f) => f.year, render: (f) => f.year },
              { key: "v", label: "Faktor (tCO₂/MWh)", num: true, sortValue: (f) => f.factor_tco2_per_mwh, render: (f) => fmt(f.factor_tco2_per_mwh, 3) },
              { key: "ver", label: "Verifikasi", sortValue: (f) => Number(f.is_verified), render: (f) => <StatusPill tone={f.is_verified ? "ok" : "act"}>{f.is_verified ? "Terverifikasi" : "Belum diverifikasi"}</StatusPill> },
              { key: "s", label: "Sumber", render: (f) => <span className="block min-w-64 text-[13px] leading-snug text-navy-75">{f.source || "–"}</span> },
              ...(canEsg ? [{ key: "a", label: "", render: (f: EmissionFactor) => <div className="flex justify-end gap-1"><Button small variant="quiet" onClick={() => setEdit(f)}>Ubah</Button><Button small variant="quiet" onClick={() => remove(f)}>Hapus</Button></div> }] : []),
            ]} />
          )}
        </Async>
        <SourceFooter note="Faktor yang dipakai untuk suatu proyek-tahun: sistem grid proyek, tahun faktor terbaru yang tidak melampaui tahun produksi. Bila sistemnya tidak punya faktor, dipakai sistem Nasional." />
      </Panel>
      <Panel title="Asumsi Emisi Proyek (Scope 1, 2, 3)" unit="Per teknologi; dipakai untuk estimasi sederhana emisi proyek">
        <Async state={scopes}>
          {(rows) => (
            <DataTable<ScopeAssumption> rows={rows} rowKey={(s) => s.id} columns={[
              { key: "t", label: "Teknologi", render: (s) => <strong>{TECH_LABEL[s.technology] ?? s.technology}</strong> },
              { key: "s1", label: "Scope 1 (tCO₂e/GWh)", num: true, render: (s) => fmt(s.scope1_tco2e_per_gwh, 2) },
              { key: "aux", label: "Impor pemakaian sendiri (%)", num: true, render: (s) => fmt(s.aux_import_pct, 2) },
              { key: "s3", label: "Scope 3 (tCO₂e/GWh)", num: true, render: (s) => fmt(s.scope3_tco2e_per_gwh, 1) },
              ...(canEsg ? [{ key: "a", label: "", render: (s: ScopeAssumption) => <div className="text-right"><Button small variant="quiet" onClick={() => setScope(s)}>Ubah</Button></div> }] : []),
            ]} />
          )}
        </Async>
        <SourceFooter source="Scope 3: median emisi siklus hidup IPCC AR5 WG3 Annex III, dipakai sebagai proksi." note="Scope 1 dan impor listrik pemakaian sendiri adalah asumsi ilustratif dan harus diganti dengan data aktual proyek." />
      </Panel>
      {edit && <FactorForm factor={edit === "new" ? undefined : edit} onClose={() => setEdit(null)} onSaved={done} />}
      {scope && <ScopeForm scope={scope} onClose={() => setScope(null)} onSaved={done} />}
    </div>
  );
}

export default function EmissionsPage() {
  const [year, setYear] = useState<number | null>(null);
  const [tab, setTab] = useState<"summary" | "config">("summary");
  const state = useApi<EmissionSummary>(`/api/emissions/summary${year ? `?year=${year}` : ""}`);
  return (
    <>
      <ActionTitle eyebrow="ESG" actions={<>
        <Link href="/emissions/methodology" className="text-[14px] font-semibold">Lihat metodologi →</Link>
        {state.data && tab === "summary" && <YearSelect years={state.data.years} value={state.data.selected_year} onChange={setYear} />}
      </>}>Emisi CO₂ Dihindari</ActionTitle>
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "summary", label: "Ringkasan" }, { id: "config", label: "Faktor Emisi dan Asumsi" }]} />
      {tab === "config" ? <Config onChanged={() => void state.reload()} /> : (
        <Async state={state}>
          {(d) => {
            if (!d.years.length) return <EmptyDataState label="Belum ada emisi dihindari" reason="Emisi dihindari dihitung dari data produksi. Tambahkan data produksi terlebih dahulu." />;
            const t = d.totals, y = d.selected_year;
            return (
              <div className="grid gap-5">
                {d.locked && <Notice tone="success">Periode {y} <strong>terkunci</strong>. Angka di bawah adalah snapshot saat dikunci dan tidak berubah walau faktor emisi atau data diubah.</Notice>}
                {t.unverified_factors && (
                  <Notice>Perhitungan tahun {y} memakai faktor emisi grid yang <strong>belum diverifikasi</strong> terhadap publikasi resmi. Angka di halaman ini bersifat indikatif sampai ESG Analyst memverifikasinya di tab Faktor Emisi dan Asumsi.</Notice>
                )}
                <Panel>
                  <CarbonImpactStat value={fmt(t.avoided_tco2e)} unit={`Emisi dihindari ${y} · tCO₂e`}>
                    <strong className="text-navy">{fmt(t.gwh, 1)} GWh × 1.000 × {fmt((t.avoided_per_gwh ?? 0) / 1000, 3)} tCO₂/MWh</strong> (faktor emisi grid rata-rata tertimbang produksi).
                    Porsi ekuitas PLN NR: <strong className="text-navy">{fmt(t.avoided_equity_tco2e)} tCO₂e</strong>.
                  </CarbonImpactStat>
                </Panel>
                <MetricTiles tiles={[
                  { label: `Kumulatif s.d. ${y}`, value: compact(d.cumulative_avoided_tco2e), unit: "tCO₂e", highlight: true, note: `Sejak ${d.years[0]}, basis 100% proyek` },
                  { label: "Emisi dihindari bersih", value: compact(t.net_avoided_tco2e), unit: "tCO₂e", note: "Setelah dikurangi Scope 1, 2 dan 3" },
                  { label: "Intensitas emisi operasional", value: fmt(t.intensity_tco2e_per_gwh, 2), unit: "tCO₂e/GWh", note: "Scope 1 + 2 per GWh diproduksi" },
                  { label: "Emisi dihindari per MW", value: fmt(d.avoided_per_mw, 0), unit: "tCO₂e/MW", note: "Per MW kapasitas beroperasi" },
                ]} />
                <div className="grid gap-5 xl:grid-cols-2">
                  <Panel title={`Emisi Proyek ${y}`}>
                    <DirectBarChart unit="Estimasi sederhana (tCO₂e), basis 100% proyek" labelWidth={210} rows={[
                      { label: "Scope 1 · emisi langsung", value: t.scope1_tco2e, display: fmt(t.scope1_tco2e) },
                      { label: "Scope 2 · listrik dibeli", value: t.scope2_tco2e, display: fmt(t.scope2_tco2e) },
                      { label: "Scope 3 · siklus hidup", value: t.scope3_tco2e, display: fmt(t.scope3_tco2e) },
                    ]} />
                    <SourceFooter note={`Total emisi proyek ${fmt(t.scope1_tco2e + t.scope2_tco2e + t.scope3_tco2e)} tCO₂e setara ${fmt(((t.scope1_tco2e + t.scope2_tco2e + t.scope3_tco2e) / (t.avoided_tco2e || 1)) * 100, 1)}% dari emisi dihindari. Asumsi per teknologi dapat diubah di tab Faktor Emisi dan Asumsi.`} />
                  </Panel>
                  <Panel title="Emisi Dihindari Kumulatif">
                    <ColumnChart unit="Kumulatif (ribu tCO₂e), basis 100% proyek" columns={d.by_year.map((r) => ({ label: String(r.year), value: r.cumulative_avoided_tco2e / 1000, display: fmt(r.cumulative_avoided_tco2e / 1000, 0), highlight: r.year === y }))} />
                  </Panel>
                </div>
                <Panel title={`Rincian per Proyek ${y}`} actions={<Button small onClick={() => exportCsv(`emisi-dihindari-${y}.csv`,
                  ["proyek", "teknologi", "sistem_grid", "tahun", "gwh", "faktor_tco2_per_mwh", "tahun_faktor", "terverifikasi", "dihindari_tco2e", "scope1", "scope2", "scope3", "dihindari_bersih", "ekuitas_pct", "dihindari_porsi_ekuitas"],
                  d.by_project.map((r) => [r.project_name, r.technology, r.grid_system, r.year, r.gwh, r.factor, r.factor_year, r.factor_verified ? "ya" : "belum", r.avoided_tco2e, r.scope1_tco2e, r.scope2_tco2e, r.scope3_tco2e, r.net_avoided_tco2e, r.equity_share_pct, r.avoided_equity_tco2e]))}>Ekspor CSV</Button>}>
                  <DataTable<EmissionRow> rows={d.by_project} rowKey={(r) => r.project_id} initialSort={{ key: "av", dir: -1 }} columns={[
                    { key: "p", label: "Proyek", sortValue: (r) => r.project_name, render: (r) => <Link href={`/projects/${r.project_id}`} className="font-bold !text-navy">{r.project_name}</Link> },
                    { key: "gwh", label: "Produksi (GWh)", num: true, sortValue: (r) => r.gwh, render: (r) => fmt(r.gwh, 1) },
                    { key: "ef", label: "Faktor (tCO₂/MWh)", num: true, sortValue: (r) => r.factor, render: (r) => <>{fmt(r.factor, 3)}<div className="text-[12px] text-navy-75">{r.factor_grid} {r.factor_year}{r.factor_verified ? "" : " · belum diverifikasi"}</div></> },
                    { key: "av", label: "Dihindari (tCO₂e)", num: true, sortValue: (r) => r.avoided_tco2e, render: (r) => <strong>{fmt(r.avoided_tco2e)}</strong> },
                    { key: "s", label: "Scope 1 / 2 / 3", num: true, render: (r) => `${fmt(r.scope1_tco2e)} / ${fmt(r.scope2_tco2e)} / ${fmt(r.scope3_tco2e)}` },
                    { key: "net", label: "Dihindari bersih", num: true, sortValue: (r) => r.net_avoided_tco2e, render: (r) => fmt(r.net_avoided_tco2e) },
                    { key: "eq", label: "Porsi ekuitas", num: true, sortValue: (r) => r.avoided_equity_tco2e, render: (r) => <>{fmt(r.avoided_equity_tco2e)}<div className="text-[12px] text-navy-75">{fmt(r.equity_share_pct, 0)}%</div></> },
                  ]} />
                  <SourceFooter source="Produksi: catatan produksi proyek. Faktor emisi: tabel Faktor Emisi Grid." note="Emisi dihindari adalah emisi baseline grid yang tergantikan, bukan kredit karbon tersertifikasi. Tahun berjalan hanya mencakup bulan yang produksinya sudah tercatat." />
                </Panel>
              </div>
            );
          }}
        </Async>
      )}
    </>
  );
}
