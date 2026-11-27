/**
 * Primitif aplikasi yang BELUM ADA di design system PLN NR (sumbernya template slide,
 * tanpa Button/Input/Modal). Dibuat hanya dari token yang ada: sudut siku, tanpa
 * bayangan pada kartu, hover meredup, satu warna sinyal (cyan di atas putih).
 * Dokumentasi: docs/DESIGN_SYSTEM.md.
 */
"use client";
import { useEffect, useMemo, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { EmptyDataState } from "../ds";

type Variant = "primary" | "secondary" | "quiet";
const BTN: Record<Variant, string> = {
  primary: "bg-navy text-white border-navy",
  secondary: "bg-white text-navy border-navy-25",
  quiet: "bg-transparent text-signal-ink border-transparent px-2",
};
export function Button({ variant = "secondary", small, className = "", ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; small?: boolean }) {
  return (
    <button type="button" {...rest} className={`dim inline-flex items-center justify-center gap-2 whitespace-nowrap border font-semibold ${small ? "h-8 px-3 text-[13px]" : "h-10 px-4 text-[14px]"} ${BTN[variant]} ${className}`} />
  );
}

export function Field({ label, hint, error, children, className = "" }: { label: string; hint?: string; error?: string; children: ReactNode; className?: string }) {
  return (
    <label className={`grid content-start gap-1.5 ${className}`}>
      <span className="text-[13px] font-semibold text-navy">{label}</span>
      {children}
      {error ? <span className="text-[12px] font-bold text-navy">▼ {error}</span> : hint ? <span className="text-[12px] text-navy-75">{hint}</span> : null}
    </label>
  );
}

/** Panel = "kartu" design system: persegi putih, garis 1px, tanpa radius/bayangan. */
export function Panel({ title, unit, actions, children, className = "" }: { title?: string; unit?: string; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 border border-line bg-white p-5 sm:p-6 ${className}`}>
      {(title || actions) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            {title && <h2 className="text-[18px] font-bold leading-tight text-navy">{title}</h2>}
            {unit && <div className="unit-line mt-1">{unit}</div>}
          </div>
          {actions && <div className="no-print flex flex-wrap gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

/** Pesan sistem. Tanpa merah: galat ditandai garis navy tebal dan glyph ▼. */
export function Notice({ tone = "info", children }: { tone?: "info" | "error" | "success"; children: ReactNode }) {
  const map = { info: "border-context-2", error: "border-navy", success: "border-teal" };
  const glyph = { info: "●", error: "▼", success: "▲" };
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`flex gap-2.5 border-l-4 bg-paper px-4 py-3 text-[14px] leading-normal text-navy ${map[tone]}`}>
      <span aria-hidden className={tone === "success" ? "text-teal" : "text-navy"}>{glyph[tone]}</span>
      <div className={tone === "error" ? "font-semibold" : ""}>{children}</div>
    </div>
  );
}

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-[1000] grid place-items-start overflow-y-auto p-4 sm:place-items-center" style={{ background: "var(--overlay-navy)" }} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className={`w-full bg-white shadow-panel ${wide ? "max-w-3xl" : "max-w-xl"}`}>
        <div className="flex items-center justify-between gap-4 border-b-2 border-navy px-6 py-4">
          <h2 className="text-[20px] font-bold text-navy">{title}</h2>
          <Button variant="quiet" small onClick={onClose} aria-label="Tutup">Tutup</Button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  );
}

export function Loading({ label = "Memuat data…" }: { label?: string }) {
  return <div className="py-10 text-center text-[14px] text-navy-75">{label}</div>;
}

/** Bungkus standar status muat/galat untuk data dari API. */
export function Async<T>({ state, children }: { state: { data: T | null; error: string | null; loading: boolean }; children: (data: T) => ReactNode }) {
  if (state.error) return <Notice tone="error">{state.error}</Notice>;
  if (!state.data) return <Loading />;
  return <>{children(state.data)}</>;
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { id: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div role="tablist" className="no-print mb-5 flex flex-wrap gap-x-6 border-b border-line">
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={value === t.id} onClick={() => onChange(t.id)}
          className={`dim -mb-px border-b-[3px] pb-2.5 pt-1 text-[15px] ${value === t.id ? "border-signal font-bold text-navy" : "border-transparent text-navy-75"}`}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export interface Column<T> {
  key: string;
  label: string;
  num?: boolean;
  render: (row: T) => ReactNode;
  /** nilai untuk pengurutan; kolom tanpa sortValue tidak dapat diurutkan */
  sortValue?: (row: T) => string | number | null;
}
/** Tabel interaktif di atas consulting/DataTable: header tebal di atas garis navy 2px,
 *  garis baris tipis, tanpa zebra, angka rata kanan dengan tabular figures. */
export function DataTable<T>({ columns, rows, rowKey, onRowClick, empty = "Tidak ada data yang cocok dengan filter", initialSort }: {
  columns: Column<T>[]; rows: T[]; rowKey: (row: T) => string | number; onRowClick?: (row: T) => void; empty?: string;
  initialSort?: { key: string; dir: 1 | -1 };
}) {
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 } | null>(initialSort ?? null);
  const sorted = useMemo(() => {
    const col = columns.find((c) => c.key === sort?.key);
    if (!sort || !col?.sortValue) return rows;
    const get = col.sortValue;
    return [...rows].sort((a, b) => {
      const x = get(a), y = get(b);
      if (x === null) return 1;
      if (y === null) return -1;
      return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "id")) * sort.dir;
    });
  }, [rows, columns, sort]);
  if (!rows.length) return <EmptyDataState label={empty} />;
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse">
        <thead>
          <tr style={{ borderBottom: "var(--rule-table)" }}>
            {columns.map((c) => (
              <th key={c.key} scope="col" aria-sort={sort?.key === c.key ? (sort.dir === 1 ? "ascending" : "descending") : undefined}
                className={`whitespace-nowrap px-3 py-2.5 text-[14px] font-bold text-navy ${c.num ? "text-right" : "text-left"}`}>
                {c.sortValue ? (
                  <button className="dim font-bold" onClick={() => setSort((s) => ({ key: c.key, dir: s?.key === c.key && s.dir === 1 ? -1 : 1 }))}>
                    {c.label} <span aria-hidden className={sort?.key === c.key ? "text-signal-ink" : "text-navy-25"}>{sort?.key === c.key && sort.dir === -1 ? "▼" : "▲"}</span>
                  </button>
                ) : c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={rowKey(r)} onClick={onRowClick ? () => onRowClick(r) : undefined} className={`border-b border-line ${onRowClick ? "cursor-pointer hover:bg-signal-tint" : ""}`}>
              {columns.map((c) => (
                <td key={c.key} className={`px-3 py-2.5 text-[15px] leading-snug text-navy ${c.num ? "num whitespace-nowrap text-right" : ""}`}>{c.render(r)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function YearSelect({ years, value, onChange }: { years: number[]; value: number | null; onChange: (y: number) => void }) {
  return (
    <label className="flex items-center gap-2 text-[13px] font-semibold text-navy">
      Tahun
      <select className="control !h-9 !w-auto" value={value ?? ""} onChange={(e) => onChange(Number(e.target.value))}>
        {years.map((y) => <option key={y} value={y}>{y}</option>)}
      </select>
    </label>
  );
}

/** Mengubah nilai input teks menjadi angka; menerima koma desimal. */
export const toNum = (v: string): number | null => (v.trim() === "" ? null : Number(v.replace(",", ".")));
