"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { Button, Field, Modal, Notice, toNum } from "./ui";

export interface RecordField { key: string; label: string; hint?: string; type?: "number" | "text" | "select"; options?: { value: string; label: string }[]; wide?: boolean; required?: boolean; integer?: boolean }

/** Form generik untuk data "satu baris per entitas per tahun" (target, investor, metrik S dan G). */
export function RecordModal({ title, endpoint, fields, initial, onClose, onSaved, transform }: {
  title: string; endpoint: string; fields: RecordField[]; initial: Record<string, unknown>; onClose: () => void; onSaved: () => void;
  /** mengubah isian sebelum dikirim; lempar Error untuk menolak */
  transform?: (body: Record<string, unknown>) => Record<string, unknown>;
}) {
  const [f, setF] = useState<Record<string, string>>(Object.fromEntries(fields.map((x) => [x.key, initial[x.key] === null || initial[x.key] === undefined ? "" : String(initial[x.key]).replace(".", x.type === "text" || x.type === "select" ? "." : ",")])));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const body: Record<string, unknown> = {};
    for (const x of fields) {
      if (x.type === "text") { body[x.key] = f[x.key]; continue; }
      const v = toNum(f[x.key]);
      if (x.required && v === null) return setError(`${x.label} wajib diisi`);
      if (v !== null && (Number.isNaN(v) || v < 0)) return setError(`${x.label} harus berupa angka tidak negatif`);
      if (v !== null && x.integer && !Number.isInteger(v)) return setError(`${x.label} harus bilangan bulat`);
      body[x.key] = v;
    }
    let payload = body;
    if (transform) { try { payload = transform(body); } catch (err) { return setError(err instanceof Error ? err.message : "Isian tidak valid"); } }
    setBusy(true);
    try { await api.send("PUT", endpoint, payload); onSaved(); }
    catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); setBusy(false); }
  }
  return (
    <Modal title={title} onClose={onClose} wide>
      <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Notice tone="error">{error}</Notice></div>}
        {fields.map((x) => (
          <Field key={x.key} label={x.label} hint={x.hint} className={x.wide ? "sm:col-span-2" : ""}>
            {x.type === "select" ? (
              <select className="control" value={f[x.key]} onChange={(e) => setF({ ...f, [x.key]: e.target.value })}>
                <option value="">Pilih…</option>
                {x.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            ) : <input className="control" inputMode={x.type === "text" ? "text" : "decimal"} value={f[x.key]} onChange={(e) => setF({ ...f, [x.key]: e.target.value })} />}
          </Field>
        ))}
        <div className="flex justify-end gap-2 sm:col-span-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary" disabled={busy}>Simpan</Button></div>
      </form>
    </Modal>
  );
}
