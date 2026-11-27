/**
 * Komponen yang DIPORT dari design system PLN NR (JSX slide -> TSX aplikasi).
 * Nilai visual (warna, tipografi, garis) identik dengan sumbernya; yang berubah
 * hanya tata letak agar responsif. Sumber tiap komponen disebut di komentarnya.
 */
import type { CSSProperties, ReactNode } from "react";

/** slide-chrome/BrandLogo — lockup raster, tidak pernah digambar ulang. */
export function BrandLogo({ tone = "color", width = 200, className }: { tone?: "color" | "white"; width?: number; className?: string }) {
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={`/assets/logo-pln-nr-${tone}.png`} alt="PLN Nusantara Renewables" width={width} height={Math.round((width * 576) / 2160)} className={className} style={{ width, height: "auto" }} />
  );
}

/** consulting/ActionTitle — judul di atas garis dengan lead-in gradien energi. */
export function ActionTitle({ children, eyebrow, actions }: { children: ReactNode; eyebrow?: string; actions?: ReactNode }) {
  return (
    <header className="mb-6">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          {eyebrow && <div className="eyebrow mb-2">{eyebrow}</div>}
          <h1 className="text-navy" style={{ font: "var(--fw-bold) var(--fs-action-sm)/1.26 var(--font-display)", letterSpacing: "var(--ls-title)", maxWidth: "44ch" }}>
            {children}
          </h1>
        </div>
        {actions && <div className="no-print flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      <div className="mt-4 flex">
        <div style={{ width: "var(--rule-title-lead)", height: 2, background: "var(--gradient-energy)" }} />
        <div className="h-0.5 flex-1 bg-context-2" />
      </div>
    </header>
  );
}

export interface Tile { label: string; value: ReactNode; unit?: string; note?: ReactNode; highlight?: boolean }
/** consulting/MetricTiles — satu tile `highlight` per baris (aturan satu sinyal). */
export function MetricTiles({ tiles, min = 190 }: { tiles: Tile[]; min?: number }) {
  return (
    <div className="grid gap-4" style={{ gridTemplateColumns: `repeat(auto-fit,minmax(${min}px,1fr))` }}>
      {tiles.map((t) => (
        <div key={t.label} className={`grid content-start gap-1.5 border-l-4 px-6 py-4 ${t.highlight ? "border-signal bg-signal-tint" : "border-context-2 bg-paper"}`}>
          <div className="text-[13px] leading-tight text-navy-75">{t.label}</div>
          <div className={`num font-bold ${t.highlight ? "text-signal-ink" : "text-navy"}`} style={{ fontSize: 32, lineHeight: 1.05 }}>
            {t.value}
            {t.unit && <span className="ml-1.5 text-[15px] font-semibold text-navy-75">{t.unit}</span>}
          </div>
          {t.note && <div className="text-[12px] leading-snug text-navy-75">{t.note}</div>}
        </div>
      ))}
    </div>
  );
}

export interface BarRow { label: string; value: number; display?: string; highlight?: boolean }
/** consulting/DirectBarChart — batang horizontal, label langsung, tanpa legenda/gridline. */
export function DirectBarChart({ unit, rows, labelWidth = 170 }: { unit?: string; rows: BarRow[]; labelWidth?: number }) {
  const peak = Math.max(...rows.map((r) => Math.abs(r.value)), 1e-9);
  return (
    <figure className="m-0">
      {unit && <figcaption className="unit-line mb-4">{unit}</figcaption>}
      <div className="grid gap-3.5">
        {rows.map((r) => (
          <div key={r.label} className="grid items-center gap-x-4 gap-y-1 sm:[grid-template-columns:var(--lw)_1fr]" style={{ "--lw": `${labelWidth}px` } as CSSProperties}>
            <div className={`text-[15px] leading-tight text-navy ${r.highlight ? "font-bold" : ""}`}>{r.label}</div>
            <div className="flex items-center gap-3">
              <div style={{ height: "var(--bar-h)", width: `${(Math.abs(r.value) / peak) * 100}%`, minWidth: 2, background: r.highlight ? "var(--signal)" : "var(--context-1)", opacity: r.highlight ? 1 : 0.9 }} />
              <div className={`num whitespace-nowrap text-[15px] font-bold ${r.highlight ? "text-signal-ink" : "text-navy"}`}>{r.display ?? r.value}</div>
            </div>
          </div>
        ))}
      </div>
    </figure>
  );
}

const MIX_FILL = ["var(--context-1)", "var(--teal)", "var(--signal)", "var(--context-3)", "var(--navy-50)", "var(--azure)", "var(--deep)"];
/** energy-finance/CapacityMixChart — satu batang 100% tersegmentasi dengan legenda. */
export function CapacityMixChart({ unit, segments }: { unit?: string; segments: { label: string; value: number; display?: string }[] }) {
  const total = segments.reduce((a, s) => a + s.value, 0) || 1;
  return (
    <figure className="m-0">
      {unit && <figcaption className="unit-line mb-4">{unit}</figcaption>}
      <div className="flex h-10">
        {segments.map((s, i) => (
          <div key={s.label} title={`${s.label}: ${s.display ?? s.value}`} className="grid place-items-center text-[13px] font-semibold text-white" style={{ width: `${(s.value / total) * 100}%`, background: MIX_FILL[i % MIX_FILL.length] }}>
            {(s.value / total) * 100 >= 8 ? `${Math.round((s.value / total) * 100)}%` : ""}
          </div>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2">
        {segments.map((s, i) => (
          <span key={s.label} className="flex items-center gap-1.5 text-[13px] text-navy-75">
            <span className="size-2.5" style={{ background: MIX_FILL[i % MIX_FILL.length] }} />
            {s.label} <strong className="num text-navy">{s.display ?? s.value}</strong>
          </span>
        ))}
      </div>
    </figure>
  );
}

/** energy-finance/CarbonImpactStat — angka emisi dihindari; konteks di sisi kanan. */
export function CarbonImpactStat({ value, unit, children }: { value: string; unit: string; children?: ReactNode }) {
  return (
    <div className="grid items-center gap-x-8 gap-y-4 md:grid-cols-[auto_1fr]">
      <div className="grid gap-1">
        <div className="eyebrow">{unit}</div>
        <div className="num font-bold text-navy" style={{ fontSize: "clamp(40px,7vw,64px)", lineHeight: 1 }}>{value}</div>
      </div>
      {children && <div className="border-line text-[15px] leading-normal text-navy-75 md:border-l md:pl-8" style={{ maxWidth: "52ch" }}>{children}</div>}
    </div>
  );
}

/** energy-finance/ReturnsSummaryCard — metrik finansial dengan garis atas. */
export function ReturnsSummaryCard({ metrics }: { metrics: { label: string; value: string; note?: string; highlight?: boolean }[] }) {
  return (
    <div className="grid gap-4" style={{ gridTemplateColumns: "repeat(auto-fit,minmax(170px,1fr))" }}>
      {metrics.map((m) => (
        <div key={m.label} className={`grid content-start gap-1.5 border-t-[3px] px-6 py-4 ${m.highlight ? "border-signal bg-signal-tint" : "border-context-2 bg-paper"}`}>
          <div className="text-[13px] leading-tight text-navy-75">{m.label}</div>
          <div className={`num font-bold ${m.highlight ? "text-signal-ink" : "text-navy"}`} style={{ fontSize: 30, lineHeight: 1 }}>{m.value}</div>
          {m.note && <div className="source-line">{m.note}</div>}
        </div>
      ))}
    </div>
  );
}

/** energy-finance/EnergyYieldProfile — kolom vertikal; nilai dicetak di atas kolom. */
export function ColumnChart({ unit, columns, height = 190 }: { unit?: string; columns: { label: string; value: number | null; display?: string; highlight?: boolean }[]; height?: number }) {
  const peak = Math.max(...columns.map((c) => c.value ?? 0), 1e-9);
  return (
    <figure className="m-0">
      {unit && <figcaption className="unit-line mb-4">{unit}</figcaption>}
      <div className="flex items-end gap-1.5" style={{ height }}>
        {columns.map((c) => (
          <div key={c.label} className="flex h-full min-w-0 flex-1 flex-col justify-end" title={c.value === null ? `${c.label}: belum ada data` : `${c.label}: ${c.display ?? c.value}`}>
            {c.value !== null && columns.length <= 14 && (
              <div className={`num mb-1 truncate text-center text-[11px] font-bold ${c.highlight ? "text-signal-ink" : "text-navy"}`}>{c.display ?? c.value}</div>
            )}
            {c.value === null ? (
              <div className="border border-b-0 border-dashed border-context-2" style={{ height: 6 }} />
            ) : (
              <div style={{ height: `${Math.max((c.value / peak) * 82, 0.5)}%`, background: c.highlight ? "var(--signal)" : "var(--context-1)" }} />
            )}
          </div>
        ))}
      </div>
      <div className="mt-2 flex gap-1.5 border-t border-line pt-2">
        {columns.map((c) => (
          <div key={c.label} className="min-w-0 flex-1 truncate text-center text-[11px] font-semibold text-navy-75">{c.label}</div>
        ))}
      </div>
    </figure>
  );
}

/** consulting/CalloutSoWhat — kotak so-what: satu angka kunci, lalu implikasinya. */
export function Callout({ label, stat, children }: { label?: string; stat?: ReactNode; children: ReactNode }) {
  return (
    <aside className="grid gap-2 bg-paper px-6 py-5" style={{ borderLeft: "var(--callout-border)" }}>
      {label && <div className="eyebrow">{label}</div>}
      {stat && <div className="num font-bold text-signal-ink" style={{ font: "var(--fw-bold) var(--fs-stat)/1.15 var(--font-display)" }}>{stat}</div>}
      <div className="text-[15px] leading-normal text-navy" style={{ maxWidth: "70ch" }}>{children}</div>
    </aside>
  );
}

/** consulting/SourceFooter — setiap tampilan berangka menyebut sumber dan catatannya. */
export function SourceFooter({ source, note }: { source?: ReactNode; note?: ReactNode }) {
  return (
    <footer className="mt-5 border-t border-line pt-3">
      <div className="source-line grid gap-0.5" style={{ maxWidth: "110ch" }}>
        {source && <div><strong className="font-semibold">Sumber:</strong> {source}</div>}
        {note && <div><strong className="font-semibold">Catatan:</strong> {note}</div>}
      </div>
    </footer>
  );
}

/** consulting/EmptyDataState — menyatakan terus terang bahwa data belum tersedia. */
export function EmptyDataState({ label = "Data belum tersedia", reason, children }: { label?: string; reason?: string; children?: ReactNode }) {
  return (
    <div className="grid justify-items-center gap-2 border border-dashed border-context-2 bg-paper p-8 text-center">
      <div className="font-bold text-navy-75">{label}</div>
      {reason && <div className="text-[13px] leading-normal text-navy-75" style={{ maxWidth: "48ch" }}>{reason}</div>}
      {children}
    </div>
  );
}

/** consulting/ProgressBar */
export function ProgressBar({ label, percent, display }: { label?: string; percent: number; display?: string }) {
  const p = Math.max(0, Math.min(100, percent));
  return (
    <div className="grid gap-1.5">
      {(label || display) && (
        <div className="flex items-baseline justify-between gap-3">
          <span className="text-[14px] text-navy">{label}</span>
          <span className="num text-[14px] font-bold text-signal-ink">{display ?? `${Math.round(p)}%`}</span>
        </div>
      )}
      <div className="h-2.5 bg-track"><div className="h-full bg-signal" style={{ width: `${p}%` }} /></div>
    </div>
  );
}

// Penyesuaian aksesibilitas terhadap sumbernya: teks putih di atas teal (3,1:1) dan biru muda
// (2,6:1) tidak lolos WCAG AA 4,5:1. "ok" dan "watch" kini teks navy di atas paper dengan garis
// kiri berwarna status; "act" tetap navy penuh. Glyph tetap membawa makna. Lihat docs/DESIGN_SYSTEM.md.
const STATUS = {
  ok: { cls: "bg-paper text-navy border-l-4 border-status-ok", glyph: "▲" },
  watch: { cls: "bg-paper text-navy border-l-4 border-status-watch", glyph: "●" },
  act: { cls: "bg-status-act text-white border-l-4 border-status-act", glyph: "▼" },
  neutral: { cls: "bg-white text-navy border border-dashed border-navy-25", glyph: "–" },
} as const;
/** governance/StatusScorecard — skala tiga langkah; glyph membawa makna, tanpa merah. */
export function StatusPill({ tone, children }: { tone: keyof typeof STATUS; children: ReactNode }) {
  const s = STATUS[tone];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 py-1 text-[13px] font-semibold leading-tight ${s.cls}`}>
      <span aria-hidden>{s.glyph}</span>{children}
    </span>
  );
}

export const riskTone = (level: string | null): keyof typeof STATUS => (level === "Low" ? "ok" : level === "Medium" ? "watch" : "act");
export const RISK_LABEL: Record<string, string> = { Low: "Rendah", Medium: "Sedang", High: "Tinggi" };
export const statusTone = (status: string): keyof typeof STATUS => (status === "Operation" ? "ok" : status === "Construction" ? "watch" : status === "Archived" ? "neutral" : "act");
