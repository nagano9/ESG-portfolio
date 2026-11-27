"use client";
import L from "leaflet";
import Link from "next/link";
import { useEffect } from "react";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";
import { fmt } from "@/lib/format";
import { STATUS_LABEL, TECH_LABEL, type DashProject } from "@/lib/types";

// Status dibedakan dengan warna skala status design system DAN glyph (aman untuk cetak grayscale).
const MARK: Record<string, { color: string; glyph: string; ink?: string }> = {
  Operation: { color: "var(--status-ok)", glyph: "▲" },
  Construction: { color: "var(--status-watch)", glyph: "●", ink: "var(--navy)" },  // navy: kontras 3,4:1 (putih hanya 2,6:1)
  Development: { color: "var(--status-act)", glyph: "▼" },
};

function icon(p: DashProject, peak: number): L.DivIcon {
  const size = Math.round(24 + 18 * Math.sqrt(p.capacity_mw / peak));
  const m = MARK[p.status] ?? MARK.Development;
  return L.divIcon({
    className: "",
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    html: `<div class="hex-marker" style="width:${size}px;height:${size}px;background:${m.color};color:${m.ink ?? "var(--white)"}">${m.glyph}</div>`,
  });
}

/** Menyesuaikan ukuran dan cakupan peta setelah kontainer selesai ditata. */
function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap();
  const key = JSON.stringify(points);
  useEffect(() => {
    const fit = () => {
      map.invalidateSize();
      if (points.length) map.fitBounds(L.latLngBounds(points).pad(0.2), { maxZoom: 8 });
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(map.getContainer());
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, key]);
  return null;
}

export default function ProjectMap({ projects, height = 420 }: { projects: DashProject[]; height?: number }) {
  const located = projects.filter((p) => p.latitude !== null && p.longitude !== null);
  const peak = Math.max(...located.map((p) => p.capacity_mw), 1);
  return (
    <div>
      <MapContainer center={[-2.5, 114]} zoom={5} minZoom={3} scrollWheelZoom={false} style={{ height, width: "100%" }}>
        <FitBounds points={located.map((p) => [p.latitude!, p.longitude!])} />
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>'
        />
        {located.map((p) => (
          <Marker key={p.id} position={[p.latitude!, p.longitude!]} icon={icon(p, peak)} title={p.name}>
            <Popup>
              <div className="grid gap-1 text-[13px] leading-snug">
                <strong className="text-[15px]">{p.name}</strong>
                <span className="text-navy-75">{p.regency ? `${p.regency}, ` : ""}{p.province}</span>
                <span>{TECH_LABEL[p.technology] ?? p.technology} · {fmt(p.capacity_mw, 1)} MW · {STATUS_LABEL[p.status]}</span>
                <span>Ekuitas PLN NR {fmt(p.equity_share_pct, 0)}%</span>
                {p.avoided_tco2e !== null && <span>Emisi dihindari {fmt(p.avoided_tco2e)} tCO₂e</span>}
                <Link href={`/projects/${p.id}`}>Lihat detail proyek →</Link>
              </div>
            </Popup>
          </Marker>
        ))}
      </MapContainer>
      <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-[13px] text-navy-75">
        {Object.entries(MARK).map(([s, m]) => (
          <span key={s} className="flex items-center gap-1.5">
            <span className="hex-marker" style={{ width: 16, height: 16, background: m.color, fontSize: 8, color: m.ink }}>{m.glyph}</span>
            {STATUS_LABEL[s]}
          </span>
        ))}
        <span>Ukuran heksagon sebanding dengan kapasitas (MW)</span>
      </div>
    </div>
  );
}
