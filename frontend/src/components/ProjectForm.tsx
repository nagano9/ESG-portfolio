"use client";
import { useState } from "react";
import { api, pendingMessage, useApi } from "@/lib/api";
import { STATUSES, STATUS_LABEL, TECHNOLOGIES, TECH_LABEL, type EmissionFactor, type JVC, type Project } from "@/lib/types";
import { Button, Field, Modal, Notice, toNum } from "./ui";

type Form = Record<"name" | "jvc_id" | "province" | "regency" | "latitude" | "longitude" | "technology" | "capacity_mw" | "status" | "cod_date" | "cod_baseline_date" | "ppa_tariff_usd_cent_kwh" | "ppa_tariff_idr_kwh" | "source_ref" | "equity_share_pct" | "grid_system", string>;
const s = (v: unknown) => (v === null || v === undefined ? "" : String(v));

export function ProjectForm({ project, onClose, onSaved, onPending }: { project?: Project; onClose: () => void; onSaved: (p: Project) => void; onPending?: (message: string) => void }) {
  const jvcs = useApi<JVC[]>("/api/jvcs");
  const factors = useApi<EmissionFactor[]>("/api/emission-factors");
  const grids = [...new Set(["Nasional", ...(factors.data ?? []).map((f) => f.grid_system), project?.grid_system ?? "Nasional"])].sort();
  const [f, setF] = useState<Form>({
    name: s(project?.name), jvc_id: s(project?.jvc_id), province: s(project?.province), regency: s(project?.regency),
    latitude: s(project?.latitude), longitude: s(project?.longitude), technology: project?.technology ?? "Solar PV",
    capacity_mw: s(project?.capacity_mw), status: project?.status ?? "Development", cod_date: s(project?.cod_date), cod_baseline_date: s(project?.cod_baseline_date),
    ppa_tariff_usd_cent_kwh: s(project?.ppa_tariff_usd_cent_kwh), ppa_tariff_idr_kwh: s(project?.ppa_tariff_idr_kwh), source_ref: s(project?.source_ref), equity_share_pct: s(project?.equity_share_pct ?? 51), grid_system: project?.grid_system ?? "Nasional",
  });
  const [errors, setErrors] = useState<Partial<Record<keyof Form, string>>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF((p) => ({ ...p, [k]: e.target.value }));

  function validate(): boolean {
    const e: Partial<Record<keyof Form, string>> = {};
    const num = (k: keyof Form, min: number, max: number, label: string, required = false) => {
      const v = toNum(f[k]);
      if (v === null) { if (required) e[k] = "Wajib diisi"; return; }
      if (Number.isNaN(v) || v < min || v > max) e[k] = label;
    };
    if (f.name.trim().length < 2) e.name = "Nama minimal 2 karakter";
    if (!f.jvc_id) e.jvc_id = "Pilih JVC";
    if (f.province.trim().length < 2) e.province = "Wajib diisi";
    num("capacity_mw", 0.001, 5000, "Kapasitas harus lebih dari 0 dan maksimal 5.000 MW", true);
    num("equity_share_pct", 0, 100, "Antara 0 dan 100", true);
    num("latitude", -11.5, 6.5, "Di luar rentang Indonesia (-11,5 s.d. 6,5)");
    num("longitude", 94.5, 141.5, "Di luar rentang Indonesia (94,5 s.d. 141,5)");
    num("ppa_tariff_usd_cent_kwh", 0, 100, "Antara 0 dan 100");
    num("ppa_tariff_idr_kwh", 0, 100000, "Antara 0 dan 100.000");
    if (f.ppa_tariff_usd_cent_kwh.trim() && f.ppa_tariff_idr_kwh.trim()) e.ppa_tariff_idr_kwh = "Isi tarif dalam USD atau Rupiah, tidak keduanya";
    if ((f.latitude.trim() === "") !== (f.longitude.trim() === "")) e.longitude = "Latitude dan longitude diisi berpasangan";
    if (f.status === "Operation" && !f.cod_date) e.cod_date = "Wajib untuk proyek beroperasi";
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function submit(ev: React.FormEvent) {
    ev.preventDefault();
    if (!validate()) return;
    setBusy(true);
    setError(null);
    const body = {
      ...f, name: f.name.trim(), jvc_id: Number(f.jvc_id), latitude: toNum(f.latitude), longitude: toNum(f.longitude),
      capacity_mw: toNum(f.capacity_mw), ppa_tariff_usd_cent_kwh: toNum(f.ppa_tariff_usd_cent_kwh), ppa_tariff_idr_kwh: toNum(f.ppa_tariff_idr_kwh), source_ref: f.source_ref.trim(),
      equity_share_pct: toNum(f.equity_share_pct), cod_date: f.cod_date || null, cod_baseline_date: f.cod_baseline_date || null, es_category: project?.es_category ?? null,
    };
    try {
      const res = project ? await api.send<Project>("PUT", `/api/projects/${project.id}`, body) : await api.send<Project>("POST", "/api/projects", body);
      const pending = pendingMessage(res);
      if (pending && onPending) onPending(pending); else onSaved(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal menyimpan");
      setBusy(false);
    }
  }
  const inp = (k: keyof Form, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <input className="control" value={f[k]} onChange={set(k)} aria-invalid={Boolean(errors[k])} {...props} />
  );

  return (
    <Modal title={project ? "Ubah Proyek" : "Tambah Proyek"} onClose={onClose} wide>
      <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Notice tone="error">{error}</Notice></div>}
        <Field label="Nama proyek" error={errors.name} className="sm:col-span-2">{inp("name", { maxLength: 255 })}</Field>
        <Field label="JVC" error={errors.jvc_id} className="sm:col-span-2">
          <select className="control" value={f.jvc_id} onChange={set("jvc_id")} aria-invalid={Boolean(errors.jvc_id)}>
            <option value="">Pilih JVC…</option>
            {(jvcs.data ?? []).map((j) => <option key={j.id} value={j.id}>{j.name}</option>)}
          </select>
        </Field>
        <Field label="Teknologi">
          <select className="control" value={f.technology} onChange={set("technology")}>
            {TECHNOLOGIES.map((t) => <option key={t} value={t}>{TECH_LABEL[t]} ({t})</option>)}
          </select>
        </Field>
        <Field label="Status">
          <select className="control" value={f.status} onChange={set("status")}>
            {STATUSES.map((t) => <option key={t} value={t}>{STATUS_LABEL[t]}</option>)}
          </select>
        </Field>
        <Field label="Kapasitas (MW)" error={errors.capacity_mw} hint="MWac untuk PLTS">{inp("capacity_mw", { inputMode: "decimal" })}</Field>
        <Field label="Tanggal COD" error={errors.cod_date} hint="Aktual atau rencana">{inp("cod_date", { type: "date" })}</Field>
        <Field label="Rencana COD awal" hint="Baseline FID/RKAP; dasar ukur pergeseran jadwal">{inp("cod_baseline_date", { type: "date" })}</Field>
        <Field label="Sistem ketenagalistrikan" hint="Menentukan faktor emisi grid">
          <select className="control" value={f.grid_system} onChange={set("grid_system")}>
            {grids.map((g) => <option key={g}>{g}</option>)}
          </select>
        </Field>
        <Field label="Provinsi" error={errors.province}>{inp("province")}</Field>
        <Field label="Kabupaten/Kota">{inp("regency")}</Field>
        <Field label="Latitude" error={errors.latitude} hint="Derajat desimal, contoh -6,700">{inp("latitude", { inputMode: "decimal" })}</Field>
        <Field label="Longitude" error={errors.longitude} hint="Derajat desimal, contoh 107,330">{inp("longitude", { inputMode: "decimal" })}</Field>
        <Field label="Tarif PPA (USD sen/kWh)" error={errors.ppa_tariff_usd_cent_kwh} hint="Kosongkan bila PPA berdenominasi Rupiah">{inp("ppa_tariff_usd_cent_kwh", { inputMode: "decimal" })}</Field>
        <Field label="Tarif PPA (Rp/kWh)" error={errors.ppa_tariff_idr_kwh} hint="Hanya untuk PPA berdenominasi Rupiah">{inp("ppa_tariff_idr_kwh", { inputMode: "decimal" })}</Field>
        <Field label="Porsi ekuitas PLN NR (%)" error={errors.equity_share_pct}>{inp("equity_share_pct", { inputMode: "decimal" })}</Field>
        <Field label="Sumber dokumen" hint="Nama berkas, tautan, atau halaman asal data proyek ini" className="sm:col-span-2">{inp("source_ref")}</Field>
        {project && <div className="sm:col-span-2"><Notice>Perubahan kapasitas, porsi ekuitas, atau sistem ketenagalistrikan memengaruhi angka terlapor dan harus disetujui pengguna lain sebelum berlaku.</Notice></div>}
        <div className="flex justify-end gap-2 sm:col-span-2">
          <Button onClick={onClose}>Batal</Button>
          <Button type="submit" variant="primary" disabled={busy}>{busy ? "Menyimpan…" : "Simpan"}</Button>
        </div>
      </form>
    </Modal>
  );
}
