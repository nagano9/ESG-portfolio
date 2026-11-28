"use client";
import { useState } from "react";
import { ActionTitle, SourceFooter } from "@/components/ds";
import { Async, Button, DataTable, Notice, Panel, YearSelect } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { fmt } from "@/lib/format";

interface Kpi { label: string; value: number | null; unit: string; digits: number }
interface Summary { year: number | null; years: number[]; kpis: Kpi[]; unverified_factors: boolean; locked: boolean }

export default function ReportsPage() {
  const [year, setYear] = useState<number | null>(null);
  const state = useApi<Summary>(`/api/reports/esg-summary${year ? `?year=${year}` : ""}`);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function download(ext: "pdf" | "xlsx", y: number | null) {
    setBusy(ext);
    setError(null);
    try { await api.download(`/api/reports/esg.${ext}${y ? `?year=${y}` : ""}`, `ringkasan-esg-pln-nr.${ext}`); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal membuat laporan"); }
    finally { setBusy(null); }
  }
  return (
    <>
      <ActionTitle eyebrow="ESG" actions={state.data && <YearSelect years={state.data.years} value={state.data.year} onChange={setYear} />}>Laporan Ringkasan ESG</ActionTitle>
      <Async state={state}>
        {(d) => (
          <div className="grid gap-5">
            {error && <Notice tone="error">{error}</Notice>}
            {d.locked ? <Notice tone="success">Periode {d.year} terkunci: angka laporan ini final dan konsisten setiap kali diunduh.</Notice>
              : <Notice>Periode {d.year} belum dikunci, sehingga angka masih bisa berubah. Admin mengunci periode di menu Pengguna dan Audit sebelum laporan dipublikasikan.</Notice>}
            {d.unverified_factors && <Notice>Laporan tahun {d.year} memakai faktor emisi grid yang belum diverifikasi. Catatan ini ikut tercetak di laporan; verifikasi faktor sebelum angka dipakai di Laporan Keberlanjutan.</Notice>}
            <Panel title={`Indikator Utama ${d.year ?? ""}`} unit="Pratinjau isi laporan · basis 100% proyek kecuali disebut lain" actions={<>
              <Button variant="primary" disabled={busy !== null || !d.year} onClick={() => download("pdf", d.year)}>{busy === "pdf" ? "Menyiapkan…" : "Unduh PDF"}</Button>
              <Button disabled={busy !== null || !d.year} onClick={() => download("xlsx", d.year)}>{busy === "xlsx" ? "Menyiapkan…" : "Unduh Excel"}</Button>
            </>}>
              <DataTable<Kpi> rows={d.kpis} rowKey={(k) => k.label} columns={[
                { key: "l", label: "Indikator", render: (k) => k.label },
                { key: "v", label: "Nilai", num: true, render: (k) => <strong>{fmt(k.value, k.digits)}</strong> },
                { key: "u", label: "Satuan", render: (k) => k.unit.replace("CO2", "CO₂") },
              ]} />
              <SourceFooter source="PLN NR Green Portfolio." note="PDF berisi indikator utama, kinerja per proyek, dan daftar portofolio. Excel menambahkan rincian Scope 1, 2, 3 per proyek dan tren tahunan pada lembar terpisah." />
            </Panel>
          </div>
        )}
      </Async>
    </>
  );
}
