"use client";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useState } from "react";
import { ActionTitle, CapacityMixChart, ColumnChart, DirectBarChart, MetricTiles, RISK_LABEL, SourceFooter, StatusPill, riskTone, statusTone } from "@/components/ds";
import { Async, DataTable, Loading, Panel, YearSelect } from "@/components/ui";
import { useApi } from "@/lib/api";
import { MONTHS, compact, fmt } from "@/lib/format";
import { STATUS_LABEL, TECH_LABEL, type Alert, type DashProject, type Dashboard } from "@/lib/types";

const ProjectMap = dynamic(() => import("@/components/ProjectMap"), { ssr: false, loading: () => <Loading label="Memuat peta…" /> });

export default function DashboardPage() {
  const [year, setYear] = useState<number | null>(null);
  const state = useApi<Dashboard>(`/api/dashboard${year ? `?year=${year}` : ""}`);
  const alerts = useApi<{ alerts: Alert[]; act: number; watch: number }>("/api/alerts");
  return (
    <Async state={state}>
      {(d) => {
        const k = d.kpis;
        const y = d.selected_year;
        const partial = k.months_reported > 0 && k.months_reported < 12;
        const span = partial ? `Jan–${MONTHS[k.last_month - 1]}` : "";
        const yoy = k.yoy_like_for_like_pct as number | null;
        return (
          <>
            <ActionTitle eyebrow="Dashboard Eksekutif" actions={<YearSelect years={d.years} value={y} onChange={setYear} />}>
              Portofolio Energi Terbarukan PLN NR
            </ActionTitle>
            <MetricTiles
              tiles={[
                { label: "Kapasitas beroperasi", value: fmt(k.operational_mw, 0), unit: "MW", note: `${fmt(k.net_equity_mw, 0)} MW porsi ekuitas, seluruh tahap` },
                { label: "Pipeline (konstruksi + pengembangan)", value: fmt(k.pipeline_mw, 0), unit: "MW", note: `${fmt(k.construction_mw, 0)} MW konstruksi · ${fmt(k.development_mw, 0)} MW pengembangan` },
                { label: `Produksi ${y ?? ""}${partial ? ` (${span})` : ""}`, value: fmt(k.production_gwh, 1), unit: "GWh", note: yoy === null || yoy === undefined ? `${k.project_count} proyek · ${k.jvc_count} JVC` : `${yoy >= 0 ? "▲" : "▼"} ${fmt(Math.abs(yoy), 1)}% dari periode dan proyek yang sama ${(y ?? 0) - 1}` },
                { label: `Emisi CO₂ dihindari ${y ?? ""}`, value: compact(k.avoided_tco2e), unit: "tCO₂e", highlight: true, note: `Kumulatif s.d. ${y ?? "–"}: ${compact(k.cumulative_avoided_tco2e)} tCO₂e` },
              ]}
            />
            {alerts.data && alerts.data.alerts.length > 0 && (
              <Panel title="Perlu Perhatian" unit={`${alerts.data.act} perlu tindakan · ${alerts.data.watch} perlu dipantau`} className="mt-5">
                <ul className="m-0 grid list-none gap-0 p-0">
                  {alerts.data.alerts.slice(0, 6).map((a) => (
                    <li key={a.title} className="grid items-center gap-x-4 gap-y-1 border-b border-line py-2.5 last:border-b-0 sm:grid-cols-[150px_1fr_auto]">
                      <StatusPill tone={a.severity}>{a.category}</StatusPill>
                      <div className="min-w-0"><div className="text-[15px] font-bold text-navy">{a.title}</div><div className="text-[13px] text-navy-75">{a.detail}</div></div>
                      <Link href={a.href} className="text-[14px] font-semibold">Lihat →</Link>
                    </li>
                  ))}
                </ul>
                {alerts.data.alerts.length > 6 && <div className="source-line mt-3">{alerts.data.alerts.length - 6} peringatan lain tidak ditampilkan; lihat halaman modul terkait.</div>}
              </Panel>
            )}
            <div className="mt-5 grid gap-5 xl:grid-cols-[1.6fr_1fr]">
              <Panel title="Peta Proyek" unit={`${d.projects.length} proyek di ${new Set(d.projects.map((p) => p.province)).size} provinsi`}>
                <ProjectMap projects={d.projects} height={560} />
              </Panel>
              <div className="grid content-start gap-5">
                <Panel title="Komposisi Teknologi">
                  <CapacityMixChart unit={`Kapasitas per teknologi (MW) · total ${fmt(k.total_mw, 0)} MW`} segments={d.by_technology.map((t) => ({ label: TECH_LABEL[t.label] ?? t.label, value: t.capacity_mw, display: fmt(t.capacity_mw, 0) }))} />
                </Panel>
                <Panel title="Status Proyek">
                  <DirectBarChart unit="Kapasitas per status (MW) · jumlah proyek" labelWidth={120}
                    rows={d.by_status.map((s) => ({ label: STATUS_LABEL[s.label], value: s.capacity_mw, display: `${fmt(s.capacity_mw, 0)} MW · ${s.count} proyek`, highlight: s.label === "Operation" }))} />
                </Panel>
                <Panel title="Produksi Tahunan">
                  <ColumnChart unit="Produksi portofolio (GWh), basis 100% proyek" height={150}
                    columns={d.annual.map((a) => ({ label: a.year === y && partial ? `${a.year}*` : String(a.year), value: a.gwh, display: fmt(a.gwh, 0), highlight: a.year === y }))} />
                  {partial && <div className="source-line mt-2">* {y} baru mencakup {span}; jangan dibandingkan langsung dengan tahun penuh.</div>}
                </Panel>
              </div>
            </div>
            <Panel title="Ringkasan Proyek" className="mt-5" actions={<Link href="/projects" className="text-[14px] font-semibold">Kelola proyek →</Link>}>
              <DataTable<DashProject>
                rowKey={(p) => p.id}
                initialSort={{ key: "mw", dir: -1 }}
                rows={d.projects}
                columns={[
                  { key: "name", label: "Proyek", sortValue: (p) => p.name, render: (p) => <Link href={`/projects/${p.id}`} className="font-bold !text-navy">{p.name}</Link> },
                  { key: "tech", label: "Teknologi", sortValue: (p) => p.technology, render: (p) => TECH_LABEL[p.technology] ?? p.technology },
                  { key: "prov", label: "Provinsi", sortValue: (p) => p.province, render: (p) => p.province },
                  { key: "status", label: "Status", sortValue: (p) => p.status, render: (p) => <StatusPill tone={statusTone(p.status)}>{STATUS_LABEL[p.status]}</StatusPill> },
                  { key: "mw", label: "Kapasitas (MW)", num: true, sortValue: (p) => p.capacity_mw, render: (p) => fmt(p.capacity_mw, 1) },
                  { key: "gwh", label: `Produksi ${y ?? ""} (GWh)`, num: true, sortValue: (p) => p.gwh, render: (p) => fmt(p.gwh, 1) },
                  { key: "co2", label: "Emisi dihindari (tCO₂e)", num: true, sortValue: (p) => p.avoided_tco2e, render: (p) => fmt(p.avoided_tco2e) },
                  { key: "risk", label: "Risiko fisik", sortValue: (p) => p.risk_level, render: (p) => (p.risk_level ? <StatusPill tone={riskTone(p.risk_level)}>{RISK_LABEL[p.risk_level]}</StatusPill> : "–") },
                ]}
              />
              <SourceFooter
                source="PLN NR Green Portfolio; produksi dari catatan produksi proyek, emisi dihindari dihitung sesuai halaman Metodologi."
                note={<>Angka produksi dan emisi berbasis 100% proyek. {k.unverified_factors && "Sebagian faktor emisi grid belum diverifikasi, sehingga angka emisi bersifat indikatif."}</>}
              />
            </Panel>
          </>
        );
      }}
    </Async>
  );
}
