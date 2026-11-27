"use client";
import { useState } from "react";
import { ActionTitle, EmptyDataState, ReturnsSummaryCard, SourceFooter, StatusPill } from "@/components/ds";
import { RecordModal, type RecordField } from "@/components/RecordModal";
import { Async, Button, DataTable, Notice, Panel, YearSelect } from "@/components/ui";
import { exportCsv, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmt } from "@/lib/format";
import type { Investor, InvestorRow, JVC } from "@/lib/types";

const FLAG = { ok: "Aman", watch: "Headroom tipis", act: "Melanggar" } as const;

export default function InvestorPage() {
  const { canPortfolio } = useAuth();
  const [year, setYear] = useState<number | null>(null);
  const state = useApi<Investor>(`/api/investor${year ? `?year=${year}` : ""}`);
  const jvcs = useApi<JVC[]>("/api/jvcs");
  const [edit, setEdit] = useState<Record<string, unknown> | null>(null);
  const fields: RecordField[] = [
    { key: "jvc_id", label: "JVC", type: "select", required: true, wide: true, options: (jvcs.data ?? []).map((j) => ({ value: String(j.id), label: j.name })) },
    { key: "year", label: "Tahun buku", required: true, integer: true },
    { key: "equity_paid_usd_million", label: "Ekuitas disetor PLN NR (USD juta)", hint: "Kumulatif sampai akhir tahun" },
    { key: "equity_unpaid_commitment_usd_million", label: "Komitmen belum disetor (USD juta)" },
    { key: "dividends_received_usd_million", label: "Dividen diterima PLN NR (USD juta)", hint: "Dalam tahun itu" },
    { key: "total_debt_usd_million", label: "Saldo utang JVC (USD juta)", hint: "Basis 100%" },
    { key: "dscr_actual", label: "DSCR aktual (x)" },
    { key: "dscr_covenant_min", label: "DSCR minimum kovenan (x)" },
    { key: "covenant_notes", label: "Kovenan lain dan statusnya", type: "text", wide: true },
    { key: "source_ref", label: "Sumber dokumen", hint: "Nama berkas, tautan, atau halaman asal angka", type: "text", wide: true },
  ];
  return (
    <>
      <ActionTitle eyebrow="Portofolio" actions={<>
        {state.data && state.data.years.length > 0 && <YearSelect years={state.data.years} value={state.data.selected_year} onChange={setYear} />}
        {canPortfolio && <Button variant="primary" onClick={() => setEdit({ year: state.data?.selected_year ?? new Date().getFullYear() - 1 })}>Isi Data JVC</Button>}
      </>}>Sudut Pandang Investor</ActionTitle>
      <Async state={state}>
        {(d) => {
          if (!d.years.length) return <EmptyDataState label="Belum ada data investor" reason="Isi ekuitas disetor, dividen, dan DSCR per JVC, atau unggah sheet InvestorJVC pada templat pengisian awal." />;
          const s = d.summary, y = d.selected_year;
          const breaches = d.rows.filter((r) => r.dscr_flag === "act");
          return (
            <div className="grid gap-5">
              {breaches.length > 0 && <Notice tone="error">DSCR di bawah kovenan pada {breaches.map((r) => `${r.jvc_name} (${fmt(r.dscr_actual, 2)}x terhadap minimum ${fmt(r.dscr_covenant_min, 2)}x)`).join("; ")}.</Notice>}
              <ReturnsSummaryCard metrics={[
                { label: "Ekuitas disetor PLN NR", value: fmt(s.equity_paid_usd_million, 1), note: `USD juta, kumulatif s.d. ${y}`, highlight: true },
                { label: "Komitmen belum disetor", value: fmt(s.equity_unpaid_commitment_usd_million, 1), note: "USD juta" },
                { label: `Dividen diterima ${y}`, value: fmt(s.dividends_received_usd_million, 2), note: `USD juta · cash yield ${s.cash_yield_pct === null ? "–" : `${fmt(s.cash_yield_pct, 1)}%`}` },
                { label: "Dividen kumulatif", value: fmt(s.cumulative_dividends_usd_million, 2), note: `USD juta · DPI ${s.dpi === null ? "–" : `${fmt(s.dpi, 2)}x`}` },
                { label: "Kovenan DSCR", value: `${s.covenant_breaches ?? 0} / ${s.covenant_watch ?? 0}`, note: "Melanggar / headroom tipis" },
              ]} />
              <Panel title={`Rincian per JVC ${y}`} unit={`Data tersedia untuk ${s.coverage}`} actions={<Button small onClick={() => exportCsv(`investor-jvc-${y}.csv`,
                ["jvc", "ekuitas_disetor", "belum_disetor", "dividen_tahun", "dividen_kumulatif", "cash_yield_pct", "dpi", "utang", "dscr_aktual", "dscr_kovenan", "headroom"],
                d.rows.filter((r) => r.has_data).map((r) => [r.jvc_name, r.equity_paid_usd_million, r.equity_unpaid_commitment_usd_million, r.dividends_received_usd_million, r.cumulative_dividends_usd_million, r.cash_yield_pct, r.dpi, r.total_debt_usd_million, r.dscr_actual, r.dscr_covenant_min, r.dscr_headroom]))}>Ekspor CSV</Button>}>
                <DataTable<InvestorRow> rows={d.rows} rowKey={(r) => r.jvc_id} columns={[
                  { key: "j", label: "JVC", sortValue: (r) => r.jvc_name, render: (r) => <div className="min-w-60"><strong>{r.jvc_name}</strong><div className="text-[12px] text-navy-75">{r.partner || "–"} · {fmt(r.capacity_mw, 0)} MW</div></div> },
                  { key: "e", label: "Ekuitas disetor", num: true, sortValue: (r) => r.equity_paid_usd_million, render: (r) => fmt(r.equity_paid_usd_million, 1) },
                  { key: "u", label: "Belum disetor", num: true, sortValue: (r) => r.equity_unpaid_commitment_usd_million, render: (r) => fmt(r.equity_unpaid_commitment_usd_million, 1) },
                  { key: "d", label: `Dividen ${y}`, num: true, sortValue: (r) => r.dividends_received_usd_million, render: (r) => fmt(r.dividends_received_usd_million, 2) },
                  { key: "cy", label: "Cash yield", num: true, sortValue: (r) => r.cash_yield_pct, render: (r) => (r.cash_yield_pct === null ? "–" : `${fmt(r.cash_yield_pct, 1)}%`) },
                  { key: "dpi", label: "DPI", num: true, sortValue: (r) => r.dpi, render: (r) => (r.dpi === null ? "–" : `${fmt(r.dpi, 2)}x`) },
                  { key: "debt", label: "Utang JVC", num: true, sortValue: (r) => r.total_debt_usd_million, render: (r) => fmt(r.total_debt_usd_million, 1) },
                  { key: "dscr", label: "DSCR aktual / kovenan", num: true, sortValue: (r) => r.dscr_headroom, render: (r) => (r.dscr_actual === null ? "–" : <>{fmt(r.dscr_actual, 2)}x / {fmt(r.dscr_covenant_min, 2)}x<div className="text-[12px] text-navy-75">headroom {r.dscr_headroom === null ? "–" : `${r.dscr_headroom >= 0 ? "+" : "−"}${fmt(Math.abs(r.dscr_headroom), 2)}x`}</div></>) },
                  { key: "f", label: "Kovenan", sortValue: (r) => r.dscr_flag, render: (r) => (r.dscr_flag ? <StatusPill tone={r.dscr_flag}>{FLAG[r.dscr_flag]}</StatusPill> : <span className="text-[13px] text-navy-75">{r.has_data ? "–" : "Belum diisi"}</span>) },
                  ...(canPortfolio && !d.locked ? [{ key: "x", label: "", render: (r: InvestorRow) => <div className="text-right"><Button small variant="quiet" onClick={() => setEdit({ ...r, year: y })}>{r.has_data ? "Ubah" : "Isi"}</Button></div> }] : []),
                ]} />
                <SourceFooter source="Laporan keuangan JVC, perjanjian pemegang saham, dan compliance certificate (input manual atau sheet InvestorJVC)."
                  note="Angka dalam USD juta. Cash yield = dividen tahun berjalan ÷ ekuitas disetor. DPI = dividen kumulatif ÷ ekuitas disetor. Headroom tipis berarti selisih DSCR terhadap kovenan di bawah 0,15x. Utang JVC berbasis 100%; angka lain porsi PLN NR." />
              </Panel>
            </div>
          );
        }}
      </Async>
      {edit && <RecordModal title="Data Investor per JVC" endpoint="/api/investor" fields={fields} initial={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); void state.reload(); }} />}
    </>
  );
}
