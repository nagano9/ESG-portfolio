"use client";
import Link from "next/link";
import { useState } from "react";
import { ActionTitle, DirectBarChart, EmptyDataState, MetricTiles, SourceFooter, StatusPill } from "@/components/ds";
import { RecordModal, type RecordField } from "@/components/RecordModal";
import { Async, Button, DataTable, Notice, Panel, YearSelect } from "@/components/ui";
import { useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { MONTHS, fmt, fmtDate, pct } from "@/lib/format";
import { STATUS_LABEL, type Performance, type PerfRow, type Project } from "@/lib/types";

const FLAG = { ok: "Tercapai", watch: "Pantau", act: "Tertinggal" } as const;

export default function PerformancePage() {
  const { canPortfolio } = useAuth();
  const [year, setYear] = useState<number | null>(null);
  const state = useApi<Performance>(`/api/performance${year ? `?year=${year}` : ""}`);
  const projects = useApi<Project[]>("/api/projects");
  const [edit, setEdit] = useState<Record<string, unknown> | null>(null);
  const fields: RecordField[] = [
    { key: "project_id", label: "Proyek", type: "select", required: true, wide: true, options: (projects.data ?? []).map((p) => ({ value: String(p.id), label: p.name })) },
    { key: "year", label: "Tahun", required: true, integer: true },
    { key: "target_gwh_rkap", label: "Target RKAP (GWh setahun)", hint: "Bila kosong, P50 dipakai sebagai target" },
    { key: "p50_gwh", label: "P50 (GWh per tahun)", hint: "Dari studi energy yield" },
    { key: "p90_gwh", label: "P90 (GWh per tahun)", hint: "Tidak boleh melebihi P50" },
    { key: "target_availability_pct", label: "Target availability (%)" },
    { key: "source_ref", label: "Sumber dokumen", hint: "Nama berkas, tautan, atau halaman asal angka", type: "text", wide: true },
    ...MONTHS.map((m, i) => ({ key: `m${i + 1}`, label: `Target ${m} (GWh)`, hint: i === 0 ? "Opsional: isi 12 bulan atau kosongkan semua" : undefined })),
  ];
  const toBody = (b: Record<string, unknown>) => {
    const monthly = MONTHS.map((_, i) => b[`m${i + 1}`] as number | null);
    const filled = monthly.filter((v) => v !== null).length;
    if (filled > 0 && filled < 12) throw new Error("Target bulanan harus diisi lengkap 12 bulan, atau dikosongkan semua");
    const body: Record<string, unknown> = Object.fromEntries(Object.entries(b).filter(([k]) => !/^m\d+$/.test(k)));
    return { ...body, monthly_gwh: filled === 12 ? monthly : null };
  };
  const withMonths = (r: Record<string, unknown>) => ({ ...r, ...Object.fromEntries(((r.monthly_gwh as number[] | null) ?? []).map((v, i) => [`m${i + 1}`, v])) });
  return (
    <>
      <ActionTitle eyebrow="Portofolio" actions={<>
        {state.data && state.data.years.length > 0 && <YearSelect years={state.data.years} value={state.data.selected_year} onChange={setYear} />}
        {canPortfolio && <Button variant="primary" onClick={() => setEdit({ year: state.data?.selected_year ?? new Date().getFullYear() })}>Isi Target</Button>}
      </>}>Target vs Aktual</ActionTitle>
      <Async state={state}>
        {(d) => {
          if (!d.rows.length) return <EmptyDataState label="Belum ada target maupun produksi" reason="Isi target RKAP atau P50/P90 per proyek, atau unggah sheet Target pada templat pengisian awal." />;
          const s = d.summary, y = d.selected_year;
          const withTarget = d.rows.filter((r) => r.achievement !== null);
          return (
            <div className="grid gap-5">
              {d.locked && <Notice tone="success">Periode {y} terkunci; target dan produksi tahun ini tidak dapat diubah.</Notice>}
              <MetricTiles tiles={[
                { label: `Capaian produksi ${y}`, value: s.achievement === null ? "–" : fmt(s.achievement * 100, 1), unit: "%", highlight: true, note: `${fmt(s.actual_gwh, 1)} dari ${fmt(s.prorata_target_gwh, 1)} GWh target prorata` },
                { label: "Proyek tertinggal", value: s.projects_behind, unit: "proyek", note: "Capaian di bawah 90% target prorata" },
                { label: "Di bawah P90", value: s.projects_below_p90, unit: "proyek", note: "Produksi disetahunkan lebih rendah dari P90" },
                { label: "Proyek bertarget", value: s.projects_with_target, unit: "proyek", note: `${d.rows.length - s.projects_with_target} proyek berproduksi tanpa target` },
              ]} />
              {withTarget.length > 0 && (
                <Panel title={`Capaian per Proyek ${y}`}>
                  <DirectBarChart unit="Aktual terhadap target prorata (%), diurutkan dari yang terendah" labelWidth={220}
                    rows={[...withTarget].sort((a, b) => a.achievement! - b.achievement!).map((r, i) => ({ label: r.project_name, value: r.achievement! * 100, display: `${pct(r.achievement)} · ${r.gap_gwh! >= 0 ? "+" : "−"}${fmt(Math.abs(r.gap_gwh!), 1)} GWh`, highlight: i === 0 }))} />
                </Panel>
              )}
              <Panel title="Rincian Target dan Realisasi">
                <DataTable<PerfRow> rows={d.rows} rowKey={(r) => r.project_id} columns={[
                  { key: "p", label: "Proyek", sortValue: (r) => r.project_name, render: (r) => <Link href={`/projects/${r.project_id}`} className="font-bold !text-navy">{r.project_name}</Link> },
                  { key: "m", label: "Bulan", num: true, render: (r) => `${r.months_reported}/12` },
                  { key: "a", label: "Aktual (GWh)", num: true, sortValue: (r) => r.actual_gwh, render: (r) => <strong>{fmt(r.actual_gwh, 1)}</strong> },
                  { key: "t", label: "Target prorata (GWh)", num: true, sortValue: (r) => r.prorata_target_gwh, render: (r) => <>{fmt(r.prorata_target_gwh, 1)}{r.target_basis && <div className="text-[12px] text-navy-75">{r.target_basis} {fmt(r.target_gwh, 1)} setahun · {r.prorata_method}</div>}</> },
                  { key: "c", label: "Capaian", num: true, sortValue: (r) => r.achievement, render: (r) => pct(r.achievement) },
                  { key: "s", label: "Status", sortValue: (r) => r.status_flag, render: (r) => (r.status_flag ? <StatusPill tone={r.status_flag}>{FLAG[r.status_flag]}</StatusPill> : <span className="text-[13px] text-navy-75">Tanpa target</span>) },
                  { key: "an", label: "Disetahunkan (GWh)", num: true, sortValue: (r) => r.annualized_gwh, render: (r) => fmt(r.annualized_gwh, 1) },
                  { key: "p5", label: "P50 / P90", num: true, render: (r) => <>{fmt(r.p50_gwh, 1)} / {fmt(r.p90_gwh, 1)}{r.below_p90 && <div className="text-[12px] font-bold text-navy">▼ di bawah P90</div>}</> },
                  ...(canPortfolio && !d.locked ? [{ key: "e", label: "", render: (r: PerfRow) => <div className="text-right"><Button small variant="quiet" onClick={() => setEdit(withMonths({ ...r, year: y }))}>Ubah target</Button></div> }] : []),
                ]} />
                <SourceFooter source="Target: RKAP dan studi energy yield (input manual atau sheet Target). Aktual: catatan produksi."
                  note="Target prorata = target setahun × porsi tahun yang sudah tercatat. Porsi itu diambil dari target bulanan bila diisi; bila tidak, dari profil musiman produksi proyek itu sendiri pada tahun penuh terakhir; bila keduanya tidak ada, linier (bulan ÷ 12). Metode yang dipakai tertulis di bawah tiap target. Tercapai mulai 100%, Pantau 90% sampai di bawah 100%, Tertinggal di bawah 90%." />
              </Panel>
              {d.schedule.length > 0 && (
                <Panel title="Pergeseran Jadwal COD" unit="Rencana COD awal dibanding COD aktual atau rencana terkini">
                  <DataTable rows={d.schedule} rowKey={(r) => r.project_id} columns={[
                    { key: "p", label: "Proyek", render: (r) => <strong>{r.project_name}</strong> },
                    { key: "s", label: "Status", render: (r) => STATUS_LABEL[r.status] },
                    { key: "b", label: "Rencana awal", num: true, render: (r) => fmtDate(r.cod_baseline_date) },
                    { key: "c", label: "COD aktual / terkini", num: true, render: (r) => fmtDate(r.cod_date) },
                    { key: "d", label: "Pergeseran", num: true, render: (r) => (r.slip_days === 0 ? "Sesuai jadwal" : `${r.slip_days > 0 ? "+" : "−"}${fmt(Math.abs(r.slip_days))} hari`) },
                    { key: "f", label: "", render: (r) => <StatusPill tone={r.slip_days <= 0 ? "ok" : r.slip_days <= 90 ? "watch" : "act"}>{r.slip_days <= 0 ? "Tepat" : r.slip_days <= 90 ? "Mundur ≤ 90 hari" : "Mundur > 90 hari"}</StatusPill> },
                  ]} />
                </Panel>
              )}
            </div>
          );
        }}
      </Async>
      {edit && <RecordModal title="Target Produksi" endpoint="/api/targets" fields={fields} initial={edit} transform={toBody} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void state.reload(); }} />}
    </>
  );
}
