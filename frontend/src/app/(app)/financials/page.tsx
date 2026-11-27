"use client";
import Link from "next/link";
import { ActionTitle, DirectBarChart, ReturnsSummaryCard, SourceFooter, StatusPill, statusTone } from "@/components/ds";
import { Async, Button, DataTable, Panel } from "@/components/ui";
import { exportCsv, useApi } from "@/lib/api";
import { fmt } from "@/lib/format";
import { STATUS_LABEL, type Financial } from "@/lib/types";

type Row = Financial & { project_id: number; project_name: string; technology: string; status: string; capacity_mw: number; equity_share_pct: number; ppa_tariff_usd_cent_kwh: number | null };
interface Overview { rows: Row[]; summary: Record<string, number | null> & { coverage: string } }

export default function FinancialsPage() {
  const state = useApi<Overview>("/api/financials");
  return (
    <>
      <ActionTitle eyebrow="Portofolio">Ringkasan Finansial</ActionTitle>
      <Async state={state}>
        {({ rows, summary: s }) => {
          const lcoe = rows.filter((r) => r.lcoe_usd_cent_kwh !== null).sort((a, b) => a.lcoe_usd_cent_kwh! - b.lcoe_usd_cent_kwh!);
          return (
            <div className="grid gap-5">
              <ReturnsSummaryCard metrics={[
                { label: "IRR proyek rata-rata", value: s.weighted_project_irr_pct !== null ? `${fmt(s.weighted_project_irr_pct, 1)}%` : "–", note: "Tertimbang kapasitas", highlight: true },
                { label: "IRR ekuitas rata-rata", value: s.weighted_equity_irr_pct !== null ? `${fmt(s.weighted_equity_irr_pct, 1)}%` : "–", note: "Tertimbang kapasitas" },
                { label: "LCOE rata-rata", value: fmt(s.weighted_lcoe_usd_cent_kwh, 2), note: "USD sen/kWh, tertimbang kapasitas" },
                { label: "Total CAPEX", value: fmt(s.total_capex_usd_million, 0), note: `USD juta · porsi ekuitas ${fmt(s.equity_capex_usd_million, 0)}` },
                { label: "CAPEX per MW", value: fmt(s.capex_per_mw_usd_million, 2), note: "USD juta per MW" },
              ]} />
              <Panel title="LCOE per Proyek">
                <DirectBarChart unit={`LCOE (USD sen/kWh), diurutkan dari yang terendah · n = ${lcoe.length} proyek`} labelWidth={220}
                  rows={lcoe.map((r, i) => ({ label: r.project_name, value: r.lcoe_usd_cent_kwh!, display: fmt(r.lcoe_usd_cent_kwh, 2), highlight: i === 0 }))} />
              </Panel>
              <Panel title="Rincian per Proyek" unit={`Data tersedia untuk ${s.coverage}`} actions={<Button small onClick={() => exportCsv("finansial-pln-nr.csv",
                ["proyek", "status", "kapasitas_mw", "ekuitas_pct", "capex_usd_juta", "opex_usd_juta_per_tahun", "irr_proyek_pct", "irr_ekuitas_pct", "lcoe_usd_sen_kwh", "tarif_ppa_usd_sen_kwh", "basis_irr"],
                rows.map((r) => [r.project_name, r.status, r.capacity_mw, r.equity_share_pct, r.capex_usd_million, r.opex_usd_million_per_year, r.project_irr_pct, r.equity_irr_pct, r.lcoe_usd_cent_kwh, r.ppa_tariff_usd_cent_kwh, r.irr_basis]))}>Ekspor CSV</Button>}>
                <DataTable<Row> rows={rows} rowKey={(r) => r.project_id} columns={[
                  { key: "p", label: "Proyek", sortValue: (r) => r.project_name, render: (r) => <Link href={`/projects/${r.project_id}`} className="font-bold !text-navy">{r.project_name}</Link> },
                  { key: "st", label: "Status", sortValue: (r) => r.status, render: (r) => <StatusPill tone={statusTone(r.status)}>{STATUS_LABEL[r.status]}</StatusPill> },
                  { key: "capex", label: "CAPEX (USD juta)", num: true, sortValue: (r) => r.capex_usd_million, render: (r) => fmt(r.capex_usd_million, 1) },
                  { key: "opex", label: "OPEX (USD juta/thn)", num: true, sortValue: (r) => r.opex_usd_million_per_year, render: (r) => fmt(r.opex_usd_million_per_year, 2) },
                  { key: "irr", label: "IRR proyek", num: true, sortValue: (r) => r.project_irr_pct, render: (r) => (r.project_irr_pct === null ? "–" : `${fmt(r.project_irr_pct, 1)}%`) },
                  { key: "eirr", label: "IRR ekuitas", num: true, sortValue: (r) => r.equity_irr_pct, render: (r) => (r.equity_irr_pct === null ? "–" : `${fmt(r.equity_irr_pct, 1)}%`) },
                  { key: "basis", label: "Basis", sortValue: (r) => r.irr_basis, render: (r) => (r.capex_usd_million === null ? "–" : r.irr_basis === "aktual" ? "Aktual" : "Estimasi") },
                  { key: "lcoe", label: "LCOE (sen/kWh)", num: true, sortValue: (r) => r.lcoe_usd_cent_kwh, render: (r) => fmt(r.lcoe_usd_cent_kwh, 2) },
                  { key: "ppa", label: "Tarif PPA (sen/kWh)", num: true, sortValue: (r) => r.ppa_tariff_usd_cent_kwh, render: (r) => fmt(r.ppa_tariff_usd_cent_kwh, 2) },
                ]} />
                <SourceFooter source="Input manual tim portofolio per proyek (halaman detail proyek)." note="Ringkasan angka kunci, bukan simulator finansial. Tingkat diskonto dan tahun mata uang LCOE mengikuti model masing-masing proyek dan belum diseragamkan; perbandingan antarproyek bersifat indikatif." />
              </Panel>
            </div>
          );
        }}
      </Async>
    </>
  );
}
