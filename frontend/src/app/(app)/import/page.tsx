"use client";
import { useRef, useState } from "react";
import { ActionTitle, MetricTiles } from "@/components/ds";
import { Button, DataTable, Notice, Panel, Tabs } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

interface Result {
  total_rows: number; created: number; updated: number; errors: { sheet?: string; row: number; message: string }[]; dry_run: boolean; committed: boolean; new_jvcs?: string[]; pending?: boolean; message?: string;
  sheets?: { sheet: string; total_rows: number; created: number; updated: number; error_count: number }[];
}
type Kind = "workbook" | "projects" | "production";
const INFO: Record<Kind, { title: string; required: string; optional: string; note: string }> = {
  workbook: { title: "Pengisian Awal", required: "Sheet JVC, Proyek, Produksi, Finansial, FaktorEmisi, Risiko (yang kosong dilewati)", optional: "Kolom sumber_dokumen di setiap sheet: jejak bukti, tidak diimpor", note: "Satu workbook untuk seluruh modul, diproses berurutan sehingga proyek baru langsung bisa dirujuk sheet lain. Data yang sudah ada diperbarui, bukan digandakan. Khusus Admin." },
  projects: { title: "Proyek", required: "name, jvc_name, province, technology, capacity_mw, status", optional: "regency, latitude, longitude, cod_date, ppa_tariff_usd_cent_kwh, equity_share_pct, grid_system", note: "Proyek dicocokkan berdasarkan nama: nama yang sudah ada diperbarui, nama baru ditambahkan. JVC yang belum ada dibuat otomatis." },
  production: { title: "Produksi", required: "project_name, period_year, gwh, sumber_dokumen", optional: "period_month (1-12; kosong atau 0 = catatan tahunan), availability_pct", note: "Periode yang sudah ada diperbarui. Capacity factor dihitung otomatis dan baris dengan capacity factor di atas 100% ditolak." },
};

export default function ImportPage() {
  const { canPortfolio, isAdmin } = useAuth();
  const [kind, setKind] = useState<Kind>(isAdmin ? "workbook" : "projects");
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const reset = () => { setFile(null); setResult(null); setError(null); if (input.current) input.current.value = ""; };

  async function run(dryRun: boolean) {
    if (!file) return;
    setBusy(true);
    setError(null);
    try { setResult(await api.upload<Result>(`/api/imports/${kind}?dry_run=${dryRun}`, file)); }
    catch (e) { setResult(null); setError(e instanceof Error ? e.message : "Gagal memproses berkas"); }
    finally { setBusy(false); }
  }
  if (!canPortfolio) return <><ActionTitle eyebrow="Data">Impor Data</ActionTitle><Notice>Impor data hanya tersedia untuk peran Portfolio Manager dan Admin.</Notice></>;
  const info = INFO[kind];
  const valid = result && result.errors.length === 0;
  return (
    <>
      <ActionTitle eyebrow="Data">Impor Data</ActionTitle>
      <Tabs value={kind} onChange={(k) => { setKind(k); reset(); }} tabs={[...(isAdmin ? [{ id: "workbook" as Kind, label: "Pengisian Awal (Excel)" }] : []), { id: "projects", label: "Proyek" }, { id: "production", label: "Produksi" }]} />
      <div className="grid gap-5">
        <Panel title={`Impor ${info.title}`} unit={kind === "workbook" ? "Berkas .xlsx dari templat, maksimal 5 MB" : "Berkas .csv atau .xlsx, baris pertama berisi nama kolom, maksimal 5 MB"}
          actions={<Button small onClick={() => api.download(`/api/imports/template/${kind}`, kind === "workbook" ? "templat-pengisian-awal-pln-nr.xlsx" : `templat-${kind}.csv`).catch((e) => setError(e.message))}>Unduh Templat</Button>}>
          <dl className="mb-5 grid gap-x-6 gap-y-2 text-[14px] leading-snug sm:grid-cols-[150px_1fr]">
            <dt className="font-semibold text-navy">{kind === "workbook" ? "Isi workbook" : "Kolom wajib"}</dt><dd className="text-navy">{info.required}</dd>
            <dt className="font-semibold text-navy">{kind === "workbook" ? "Jejak bukti" : "Kolom opsional"}</dt><dd className="text-navy-75">{info.optional}</dd>
            <dt className="font-semibold text-navy">Aturan</dt><dd className="text-navy-75">{info.note} Bila ada satu baris gagal, tidak ada data yang disimpan.</dd>
          </dl>
          <div className="flex flex-wrap items-center gap-3 border border-dashed border-context-2 bg-paper p-5">
            <input ref={input} type="file" accept={kind === "workbook" ? ".xlsx" : ".csv,.xlsx"} aria-label="Berkas impor" className="min-w-0 flex-1 text-[14px] text-navy file:mr-4 file:h-10 file:cursor-pointer file:border file:border-solid file:border-navy-25 file:bg-white file:px-4 file:font-semibold file:text-navy"
              onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); setError(null); }} />
            <Button disabled={!file || busy} onClick={() => run(true)}>{busy ? "Memproses…" : "1. Validasi"}</Button>
            <Button variant="primary" disabled={!valid || busy || result?.committed || result?.pending} onClick={() => run(false)}>2. Impor</Button>
          </div>
        </Panel>
        {error && <Notice tone="error">{error}</Notice>}
        {result && (
          <Panel title={result.pending ? "Diajukan untuk Persetujuan" : result.committed ? "Hasil Impor" : "Hasil Validasi"}>
            <div className="mb-5">
              {result.pending ? <Notice tone="success">{result.message} Data baru berlaku setelah disetujui di menu Persetujuan.</Notice>
                : result.committed ? <Notice tone="success">Impor selesai dan tercatat di audit log.</Notice>
                : valid ? <Notice tone="success">Seluruh baris valid. Tekan <strong>2. Impor</strong> untuk menyimpan.</Notice>
                : <Notice tone="error">{result.errors.length} baris bermasalah. Perbaiki berkas lalu validasi ulang; belum ada data yang disimpan.</Notice>}
            </div>
            <MetricTiles tiles={[
              { label: "Baris dibaca", value: result.total_rows },
              { label: result.committed ? "Ditambahkan" : "Akan ditambahkan", value: result.created, highlight: true },
              { label: result.committed ? "Diperbarui" : "Akan diperbarui", value: result.updated },
              { label: "Baris bermasalah", value: result.errors.length },
            ]} />
            {result.new_jvcs && result.new_jvcs.length > 0 && <div className="mt-4"><Notice>JVC baru {result.committed ? "dibuat" : "akan dibuat"}: {result.new_jvcs.join(", ")}</Notice></div>}
            {result.sheets && (
              <div className="mt-5">
                <DataTable rows={result.sheets} rowKey={(r) => r.sheet} columns={[
                  { key: "s", label: "Sheet", render: (r) => <strong>{r.sheet}</strong> },
                  { key: "t", label: "Baris dibaca", num: true, render: (r) => r.total_rows },
                  { key: "c", label: "Baru", num: true, render: (r) => r.created },
                  { key: "u", label: "Diperbarui", num: true, render: (r) => r.updated },
                  { key: "e", label: "Bermasalah", num: true, render: (r) => r.error_count },
                ]} />
              </div>
            )}
            {result.errors.length > 0 && (
              <div className="mt-5">
                <DataTable rows={result.errors} rowKey={(e) => `${e.sheet}-${e.row}-${e.message}`} columns={[
                  ...(result.sheets ? [{ key: "s", label: "Sheet", render: (e: Result["errors"][number]) => e.sheet ?? "" }] : []),
                  { key: "r", label: "Baris", num: true, render: (e) => e.row },
                  { key: "m", label: "Masalah", render: (e) => e.message },
                ]} />
              </div>
            )}
          </Panel>
        )}
      </div>
    </>
  );
}
