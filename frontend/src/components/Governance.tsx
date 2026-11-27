"use client";
import { useState } from "react";
import { useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmt } from "@/lib/format";
import { Attachments } from "./Attachments";
import { EmptyDataState, MetricTiles, SourceFooter } from "./ds";
import { RecordModal, type RecordField } from "./RecordModal";
import { Async, Button, DataTable, Notice, Panel, YearSelect } from "./ui";

interface Gov {
  years: number[]; selected_year: number | null; locked: boolean; row: Record<string, number | string | null> | null;
  derived: { directors_female_pct: number | null; commissioners_independent_pct: number | null; whistleblower_resolution_pct: number | null } | null;
  gri_map: { metric: string; reference: string; definition: string }[];
}
const FIELDS: RecordField[] = [
  { key: "year", label: "Tahun pelaporan", required: true, integer: true },
  { key: "directors_total", label: "Jumlah direksi", integer: true },
  { key: "directors_female", label: "Direksi perempuan", integer: true },
  { key: "commissioners_total", label: "Jumlah dewan komisaris", integer: true },
  { key: "commissioners_independent", label: "Komisaris independen", integer: true },
  { key: "anticorruption_training_pct", label: "Pelatihan antikorupsi (% karyawan)" },
  { key: "code_of_conduct_signed_pct", label: "Pedoman perilaku ditandatangani (%)" },
  { key: "whistleblower_reports_received", label: "Laporan WBS diterima", integer: true },
  { key: "whistleblower_reports_resolved", label: "Laporan WBS diselesaikan", integer: true },
  { key: "corruption_cases", label: "Kasus korupsi terkonfirmasi", integer: true },
  { key: "regulatory_sanctions", label: "Sanksi regulator", integer: true },
  { key: "source_ref", label: "Sumber dokumen", hint: "Mis. Laporan Tahunan, laporan GCG", type: "text", wide: true },
];
const n = (v: unknown, d = 0) => fmt(typeof v === "number" ? v : null, d);

/** Metrik tata kelola tingkat korporat PLN NR (satu baris per tahun, bukan per proyek). */
export function Governance() {
  const { canEsg } = useAuth();
  const [year, setYear] = useState<number | null>(null);
  const state = useApi<Gov>(`/api/governance${year ? `?year=${year}` : ""}`);
  const [edit, setEdit] = useState<Record<string, unknown> | null>(null);
  return (
    <div className="grid gap-5">
      <Async state={state}>
        {(d) => (
          <>
            <div className="no-print flex flex-wrap items-center justify-end gap-2">
              {d.years.length > 0 && <YearSelect years={d.years} value={d.selected_year} onChange={setYear} />}
              {canEsg && <Button variant="primary" onClick={() => setEdit(d.row && !d.locked ? d.row : { year: new Date().getFullYear() - 1 })}>{d.row && !d.locked ? "Ubah" : "Isi Tahun Baru"}</Button>}
            </div>
            {d.locked && <Notice tone="success">Periode {d.selected_year} terkunci; metrik tahun ini tidak dapat diubah.</Notice>}
            {!d.row || !d.derived ? <EmptyDataState label="Belum ada metrik tata kelola" reason="Isi per tahun, atau unggah sheet TataKelola pada templat pengisian awal." /> : (
              <>
                <MetricTiles tiles={[
                  { label: "Komisaris independen", value: n(d.derived.commissioners_independent_pct, 0), unit: "%", highlight: true, note: `${n(d.row.commissioners_independent)} dari ${n(d.row.commissioners_total)} anggota` },
                  { label: "Perempuan di direksi", value: n(d.derived.directors_female_pct, 0), unit: "%", note: `${n(d.row.directors_female)} dari ${n(d.row.directors_total)} anggota` },
                  { label: "Pelatihan antikorupsi", value: n(d.row.anticorruption_training_pct, 0), unit: "%", note: `Pedoman perilaku ditandatangani ${n(d.row.code_of_conduct_signed_pct, 0)}%` },
                  { label: "Laporan WBS terselesaikan", value: n(d.derived.whistleblower_resolution_pct, 0), unit: "%", note: `${n(d.row.whistleblower_reports_received)} diterima · ${n(d.row.corruption_cases)} kasus korupsi · ${n(d.row.regulatory_sanctions)} sanksi` },
                ]} />
                <Panel title="Pemetaan ke Standar Pelaporan" unit="Rujukan indikatif ke GRI Standards">
                  <DataTable rows={d.gri_map} rowKey={(r) => r.metric} columns={[
                    { key: "m", label: "Metrik", render: (r) => <strong>{r.metric}</strong> },
                    { key: "r", label: "Rujukan GRI", render: (r) => r.reference },
                    { key: "d", label: "Definisi di aplikasi", render: (r) => r.definition },
                  ]} />
                  <SourceFooter source={String(d.row.source_ref || "Belum dicantumkan")} note="Tingkat korporat PLN NR, posisi akhir tahun. Pemetaan harus dikonfirmasi tim pelaporan; POJK 51/2017 dan IFRS S2 belum dipetakan." />
                </Panel>
              </>
            )}
          </>
        )}
      </Async>
      <Attachments entity="corporate" title="Dokumen Bukti Korporat" />
      {edit && <RecordModal title="Metrik Tata Kelola Korporat" endpoint="/api/governance" fields={FIELDS} initial={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void state.reload(); }} />}
    </div>
  );
}
