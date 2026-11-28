"use client";
import { useState } from "react";
import { ActionTitle, EmptyDataState, MetricTiles, SourceFooter } from "@/components/ds";
import { Governance } from "@/components/Governance";
import { RecordModal, type RecordField } from "@/components/RecordModal";
import { Async, Button, DataTable, Notice, Panel, Tabs, YearSelect } from "@/components/ui";
import { exportCsv, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmt } from "@/lib/format";
import type { EsgMetrics, MetricRow, Project } from "@/lib/types";

const n = (v: unknown, d = 0) => fmt(typeof v === "number" ? v : null, d);
const METRICS: RecordField[] = [
  { key: "work_hours", label: "Jam kerja", hint: "Karyawan dan kontraktor" },
  { key: "lti_count", label: "Lost time injury (LTI)", integer: true },
  { key: "fatalities", label: "Fatalitas", integer: true },
  { key: "workforce_total", label: "Total tenaga kerja", integer: true },
  { key: "workforce_local", label: "Tenaga kerja lokal", integer: true },
  { key: "workforce_female", label: "Pekerja perempuan", integer: true },
  { key: "grievances_received", label: "Pengaduan diterima", integer: true },
  { key: "grievances_resolved", label: "Pengaduan diselesaikan", integer: true },
  { key: "land_acquired_ha", label: "Lahan dibebaskan (ha)" },
  { key: "households_affected", label: "KK terdampak", integer: true },
  { key: "water_m3", label: "Konsumsi air (m³)" },
  { key: "hazardous_waste_ton", label: "Limbah B3 (ton)" },
  { key: "environmental_incidents", label: "Insiden lingkungan", integer: true },
  { key: "csr_idr_million", label: "Belanja CSR/TJSL (Rp juta)" },
  { key: "tkdn_pct", label: "TKDN (%)" },
];

export default function EsgMetricsPage() {
  const { canEsg } = useAuth();
  const [year, setYear] = useState<number | null>(null);
  const state = useApi<EsgMetrics>(`/api/esg-metrics${year ? `?year=${year}` : ""}`);
  const projects = useApi<Project[]>("/api/projects");
  const [edit, setEdit] = useState<Record<string, unknown> | null>(null);
  const [tab, setTab] = useState<"project" | "corporate">("project");
  const fields: RecordField[] = [
    { key: "project_id", label: "Proyek", type: "select", required: true, wide: true, options: (projects.data ?? []).map((p) => ({ value: String(p.id), label: p.name })) },
    { key: "year", label: "Tahun pelaporan", required: true, integer: true }, ...METRICS,
    { key: "source_ref", label: "Sumber dokumen", hint: "Nama berkas, tautan, atau halaman asal angka", type: "text", wide: true },
  ];
  return (
    <>
      <ActionTitle eyebrow="ESG" actions={tab === "project" && <>
        {state.data && state.data.years.length > 0 && <YearSelect years={state.data.years} value={state.data.selected_year} onChange={setYear} />}
        {canEsg && <Button variant="primary" onClick={() => setEdit({ year: state.data?.selected_year ?? new Date().getFullYear() - 1 })}>Isi Metrik</Button>}
      </>}>Metrik Sosial, Lingkungan dan Tata Kelola</ActionTitle>
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "project", label: "Sosial dan Lingkungan (per proyek)" }, { id: "corporate", label: "Tata Kelola (korporat)" }]} />
      {tab === "corporate" ? <Governance /> : <Async state={state}>
        {(d) => {
          if (!d.years.length) return <EmptyDataState label="Belum ada metrik sosial dan tata kelola" reason="Isi per proyek per tahun, atau unggah sheet MetrikESG pada templat pengisian awal." />;
          const s = d.summary, y = d.selected_year;
          return (
            <div className="grid gap-5">
              {d.locked && <Notice tone="success">Periode {y} terkunci; metrik tahun ini tidak dapat diubah.</Notice>}
              {(s.fatalities ?? 0) > 0 && <Notice tone="error">{n(s.fatalities)} fatalitas tercatat pada {y}.</Notice>}
              <MetricTiles tiles={[
                { label: "LTIFR", value: n(s.ltifr, 2), highlight: true, note: `${n(s.lti_count)} LTI per ${n((s.work_hours ?? 0) / 1e6, 2)} juta jam kerja · ${n(s.fatalities)} fatalitas` },
                { label: "Tenaga kerja lokal", value: n(s.local_pct, 1), unit: "%", note: `Dari ${n(s.workforce_total)} tenaga kerja · perempuan ${n(s.female_pct, 1)}%` },
                { label: "Pengaduan terselesaikan", value: n(s.grievance_resolution_pct, 0), unit: "%", note: `${n(s.grievances_received)} pengaduan diterima` },
                { label: "Insiden lingkungan", value: n(s.environmental_incidents), unit: "kejadian", note: `Limbah B3 ${n(s.hazardous_waste_ton, 2)} ton · air ${n(s.water_m3)} m³` },
              ]} />
              <Panel title={`Rincian per Proyek ${y}`} unit={`Data tersedia untuk ${s.coverage}`} actions={<Button small onClick={() => exportCsv(`metrik-esg-${y}.csv`, ["proyek", "ltifr", ...METRICS.map((m) => m.key)], d.rows.map((r) => [r.project_name, r.ltifr, ...METRICS.map((m) => r[m.key] as number | null)]))}>Ekspor CSV</Button>}>
                <DataTable<MetricRow> rows={d.rows} rowKey={(r) => r.project_id} columns={[
                  { key: "p", label: "Proyek", sortValue: (r) => r.project_name, render: (r) => <strong>{r.project_name}</strong> },
                  { key: "l", label: "LTIFR", num: true, sortValue: (r) => r.ltifr, render: (r) => <>{n(r.ltifr, 2)}<div className="text-[12px] text-navy-75">{n(r.lti_count)} LTI · {n(r.fatalities)} fatal</div></> },
                  { key: "w", label: "Tenaga kerja", num: true, render: (r) => <>{n(r.workforce_total)}<div className="text-[12px] text-navy-75">lokal {n(r.workforce_local)} · perempuan {n(r.workforce_female)}</div></> },
                  { key: "g", label: "Pengaduan selesai", num: true, render: (r) => `${n(r.grievances_resolved)} / ${n(r.grievances_received)}` },
                  { key: "la", label: "Lahan (ha) / KK", num: true, render: (r) => `${n(r.land_acquired_ha, 1)} / ${n(r.households_affected)}` },
                  { key: "wa", label: "Air (m³)", num: true, render: (r) => n(r.water_m3) },
                  { key: "b3", label: "Limbah B3 (ton)", num: true, render: (r) => n(r.hazardous_waste_ton, 2) },
                  { key: "i", label: "Insiden", num: true, render: (r) => n(r.environmental_incidents) },
                  { key: "c", label: "CSR (Rp juta)", num: true, render: (r) => n(r.csr_idr_million) },
                  { key: "t", label: "TKDN", num: true, render: (r) => (typeof r.tkdn_pct === "number" ? `${fmt(r.tkdn_pct, 1)}%` : "–") },
                  ...(canEsg && !d.locked ? [{ key: "x", label: "", render: (r: MetricRow) => <div className="text-right"><Button small variant="quiet" onClick={() => setEdit(r)}>Ubah</Button></div> }] : []),
                ]} />
                <SourceFooter source="Laporan K3, RKL-RPL, laporan TJSL, dan data SDM proyek (input manual atau sheet MetrikESG)."
                  note="LTIFR = LTI × 1.000.000 ÷ jam kerja. Rasio portofolio hanya memakai proyek yang mengisi pembilang dan penyebutnya. Sel kosong berarti belum dilaporkan, bukan nol." />
              </Panel>
              <Panel title="Pemetaan ke Standar Pelaporan" unit="Rujukan indikatif ke GRI Standards">
                <DataTable rows={d.gri_map} rowKey={(r) => r.metric} columns={[
                  { key: "m", label: "Metrik", render: (r) => <strong>{r.metric}</strong> },
                  { key: "r", label: "Rujukan GRI", render: (r) => r.reference },
                  { key: "d", label: "Definisi di aplikasi", render: (r) => r.definition.replace("CO2", "CO₂").replace("m3", "m³") },
                ]} />
                <SourceFooter note="Pemetaan ini harus dikonfirmasi tim pelaporan sebelum dipakai. Pemetaan ke POJK 51/2017 dan IFRS S2 belum dibuat." />
              </Panel>
            </div>
          );
        }}
      </Async>}
      {edit && <RecordModal title="Metrik Sosial, Lingkungan dan Tata Kelola" endpoint="/api/esg-metrics" fields={fields} initial={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void state.reload(); }} />}
    </>
  );
}
