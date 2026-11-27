"use client";
import Link from "next/link";
import { ActionTitle, Callout, SourceFooter, StatusPill } from "@/components/ds";
import { Async, Button, DataTable, Panel } from "@/components/ui";
import { useApi } from "@/lib/api";
import { fmt } from "@/lib/format";
import { TECH_LABEL, type EmissionFactor, type EmissionRow, type ScopeAssumption } from "@/lib/types";

interface Methodology {
  example: (EmissionRow & { scope1_tco2e_per_gwh: number; aux_import_pct: number; scope3_tco2e_per_gwh: number }) | null;
  factors: EmissionFactor[]; scopes: ScopeAssumption[];
}

function Formula({ children }: { children: React.ReactNode }) {
  return <div className="num my-3 overflow-x-auto border-l-4 border-context-2 bg-paper px-5 py-3 text-[15px] font-bold leading-relaxed text-navy">{children}</div>;
}
function Step({ n, title, children }: { n: string; title: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-x-5 gap-y-2 border-b border-line py-5 last:border-b-0 sm:grid-cols-[52px_1fr]">
      {/* Penomoran memakai heksagon — perangkat penomoran milik design system */}
      <div className="grid size-11 place-items-center bg-signal text-[15px] font-bold text-white" style={{ clipPath: "var(--hex-clip)" }}>{n}</div>
      <div className="min-w-0"><h3 className="text-[17px] font-bold text-navy">{title}</h3><div className="mt-1 text-[15px] leading-relaxed text-navy" style={{ maxWidth: "82ch" }}>{children}</div></div>
    </div>
  );
}

export default function MethodologyPage() {
  const state = useApi<Methodology>("/api/emissions/methodology");
  return (
    <>
      <ActionTitle eyebrow="ESG · Metodologi" actions={<Button onClick={() => window.print()}>Cetak</Button>}>Metodologi Perhitungan Emisi Dihindari</ActionTitle>
      <Async state={state}>
        {(d) => {
          const e = d.example;
          return (
            <div className="grid gap-5">
              <Panel title="Rumus">
                <Step n="01" title="Emisi dihindari">
                  Listrik terbarukan yang disalurkan ke grid menggantikan listrik dari bauran pembangkit sistem tersebut. Emisi yang tergantikan dihitung dengan faktor emisi grid sistem ketenagalistrikan tempat proyek tersambung.
                  <Formula>Emisi dihindari (tCO₂e) = Produksi (GWh) × 1.000 (MWh/GWh) × Faktor emisi grid (tCO₂/MWh)</Formula>
                </Step>
                <Step n="02" title="Pemilihan faktor emisi">
                  Untuk setiap proyek dan tahun produksi dipakai faktor sistem grid proyek dengan tahun terbaru yang tidak melampaui tahun produksi. Bila belum ada faktor pada atau sebelum tahun produksi, dipakai faktor paling awal sistem itu. Bila sistemnya tidak punya faktor sama sekali, dipakai sistem Nasional.
                </Step>
                <Step n="03" title="Emisi proyek: Scope 1, 2 dan 3 (estimasi sederhana)">
                  <Formula>
                    Scope 1 = Produksi (GWh) × asumsi Scope 1 (tCO₂e/GWh)<br />
                    Scope 2 = Produksi (GWh) × 1.000 × impor pemakaian sendiri (%) × Faktor emisi grid<br />
                    Scope 3 = Produksi (GWh) × asumsi siklus hidup (tCO₂e/GWh)
                  </Formula>
                  Asumsi ditetapkan per teknologi dan dapat diubah. Ini adalah penyaringan awal, bukan inventarisasi GRK sesuai GHG Protocol.
                </Step>
                <Step n="04" title="Indikator turunan">
                  <Formula>
                    Emisi dihindari bersih = Emisi dihindari − (Scope 1 + Scope 2 + Scope 3)<br />
                    Intensitas emisi operasional = (Scope 1 + Scope 2) ÷ Produksi (GWh)<br />
                    Porsi ekuitas PLN NR = Emisi dihindari × porsi ekuitas (%)<br />
                    Kumulatif = jumlah emisi dihindari seluruh tahun sampai tahun pelaporan
                  </Formula>
                </Step>
                <Step n="05" title="Capacity factor">
                  <Formula>Capacity factor = Produksi (MWh) ÷ (Kapasitas terpasang (MW) × jam dalam periode)</Formula>
                  Jam dalam periode mengikuti kalender: 8.760 jam per tahun (8.784 pada tahun kabisat) atau jumlah hari bulan itu × 24. Bila suatu proyek-tahun memiliki catatan bulanan, jumlah bulanan dipakai dan catatan tahunan diabaikan agar tidak terhitung ganda.
                </Step>
              </Panel>

              {e && (
                <Panel title="Contoh Perhitungan" unit={`${e.project_name} · tahun ${e.year} · angka langsung dari basis data`}>
                  <div className="num grid gap-2 text-[15px] leading-relaxed text-navy">
                    <div><span className="text-navy-75">Produksi:</span> <strong>{fmt(e.gwh, 3)} GWh</strong></div>
                    <div><span className="text-navy-75">Faktor emisi:</span> <strong>{fmt(e.factor, 3)} tCO₂/MWh</strong> (sistem {e.factor_grid}, tahun faktor {e.factor_year ?? "–"}{e.factor_verified ? "" : ", belum diverifikasi"})</div>
                    <Formula>
                      Emisi dihindari = {fmt(e.gwh, 3)} × 1.000 × {fmt(e.factor, 3)} = {fmt(e.avoided_tco2e)} tCO₂e<br />
                      Scope 1 = {fmt(e.gwh, 3)} × {fmt(e.scope1_tco2e_per_gwh, 2)} = {fmt(e.scope1_tco2e)} tCO₂e<br />
                      Scope 2 = {fmt(e.gwh, 3)} × 1.000 × {fmt(e.aux_import_pct, 2)}% × {fmt(e.factor, 3)} = {fmt(e.scope2_tco2e)} tCO₂e<br />
                      Scope 3 = {fmt(e.gwh, 3)} × {fmt(e.scope3_tco2e_per_gwh, 1)} = {fmt(e.scope3_tco2e)} tCO₂e<br />
                      Emisi dihindari bersih = {fmt(e.avoided_tco2e)} − ({fmt(e.scope1_tco2e)} + {fmt(e.scope2_tco2e)} + {fmt(e.scope3_tco2e)}) = {fmt(e.net_avoided_tco2e)} tCO₂e<br />
                      Porsi ekuitas PLN NR = {fmt(e.avoided_tco2e)} × {fmt(e.equity_share_pct, 0)}% = {fmt(e.avoided_equity_tco2e)} tCO₂e
                    </Formula>
                  </div>
                  <Callout label="Hasil" stat={`${fmt(e.avoided_tco2e)} tCO₂e`}>
                    Emisi dihindari {e.project_name} tahun {e.year}, basis 100% proyek. Setiap perubahan faktor emisi atau data produksi langsung mengubah contoh ini.
                  </Callout>
                </Panel>
              )}

              <Panel title="Faktor Emisi Grid yang Berlaku" actions={<Link href="/emissions" className="text-[14px] font-semibold">Ubah di Emisi Dihindari →</Link>}>
                <DataTable<EmissionFactor> rows={d.factors} rowKey={(f) => f.id} empty="Belum ada faktor emisi" columns={[
                  { key: "g", label: "Sistem", render: (f) => <strong>{f.grid_system}</strong> },
                  { key: "y", label: "Tahun", num: true, render: (f) => f.year },
                  { key: "v", label: "Faktor (tCO₂/MWh)", num: true, render: (f) => fmt(f.factor_tco2_per_mwh, 3) },
                  { key: "ver", label: "Verifikasi", render: (f) => <StatusPill tone={f.is_verified ? "ok" : "act"}>{f.is_verified ? "Terverifikasi" : "Belum diverifikasi"}</StatusPill> },
                  { key: "s", label: "Sumber", render: (f) => <span className="block min-w-64 text-[13px] leading-snug text-navy-75">{f.source || "–"}</span> },
                ]} />
              </Panel>

              <Panel title="Asumsi Emisi Proyek per Teknologi">
                <DataTable<ScopeAssumption> rows={d.scopes} rowKey={(s) => s.id} columns={[
                  { key: "t", label: "Teknologi", render: (s) => <strong>{TECH_LABEL[s.technology] ?? s.technology}</strong> },
                  { key: "s1", label: "Scope 1 (tCO₂e/GWh)", num: true, render: (s) => fmt(s.scope1_tco2e_per_gwh, 2) },
                  { key: "aux", label: "Impor pemakaian sendiri (%)", num: true, render: (s) => fmt(s.aux_import_pct, 2) },
                  { key: "s3", label: "Scope 3 (tCO₂e/GWh)", num: true, render: (s) => fmt(s.scope3_tco2e_per_gwh, 1) },
                ]} />
                <SourceFooter source="Scope 3: median emisi siklus hidup per teknologi, IPCC AR5 WG3 Annex III (gCO₂e/kWh, setara tCO₂e/GWh)." note="Angka siklus hidup IPCC mencakup seluruh tahapan, sehingga pemakaiannya sebagai Scope 3 bersifat konservatif (cenderung melebihkan emisi proyek)." />
              </Panel>

              <Panel title="Batasan">
                <ol className="grid gap-2 text-[15px] leading-relaxed text-navy" style={{ maxWidth: "88ch" }}>
                  <li><strong>Bukan kredit karbon.</strong> Emisi dihindari adalah baseline grid yang tergantikan; angka ini tidak melalui validasi dan verifikasi skema karbon mana pun.</li>
                  <li><strong>Faktor emisi harus diverifikasi.</strong> Nilai awal di aplikasi adalah placeholder. Angka resmi diambil dari publikasi Faktor Emisi GRK Sistem Ketenagalistrikan, Ditjen Ketenagalistrikan Kementerian ESDM, lalu ditandai terverifikasi.</li>
                  <li><strong>Basis pelaporan.</strong> Angka utama berbasis 100% proyek; porsi ekuitas PLN NR ditampilkan terpisah. Pilih satu basis secara konsisten untuk laporan keberlanjutan.</li>
                  <li><strong>Produksi.</strong> Idealnya memakai energi bersih yang disalurkan ke grid (kWh ekspor pada titik transaksi), bukan produksi bruto.</li>
                </ol>
              </Panel>
            </div>
          );
        }}
      </Async>
    </>
  );
}
