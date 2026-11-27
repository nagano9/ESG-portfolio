/** Format angka Indonesia: titik ribuan, koma desimal (aturan konten design system). */
export function fmt(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  return new Intl.NumberFormat("id-ID", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
}
export const pct = (fraction: number | null | undefined, digits = 1) =>
  fraction === null || fraction === undefined ? "–" : `${fmt(fraction * 100, digits)}%`;

/** Angka besar ringkas: 1.234.567 -> "1,23 juta". */
export function compact(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  if (Math.abs(value) >= 1e6) return `${fmt(value / 1e6, 2)} juta`;
  if (Math.abs(value) >= 1e4) return `${fmt(value / 1e3, 1)} ribu`;
  return fmt(value, 0);
}
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "–";
  const d = new Date(iso);
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}
export const period = (year: number, month: number) => (month === 0 ? `${year} (tahunan)` : `${MONTHS[month - 1]} ${year}`);
