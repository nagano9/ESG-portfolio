"use client";
import { useState } from "react";
import { ActionTitle } from "@/components/ds";
import { useDialog } from "@/components/Dialog";
import { Async, Button, DataTable, Field, Modal, Notice, Panel, toNum } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmt } from "@/lib/format";
import type { JVC } from "@/lib/types";

function JvcForm({ jvc, onClose, onSaved }: { jvc?: JVC; onClose: () => void; onSaved: () => void }) {
  const [f, setF] = useState({ name: jvc?.name ?? "", partner: jvc?.partner ?? "", established_year: jvc?.established_year ? String(jvc.established_year) : "", description: jvc?.description ?? "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (f.name.trim().length < 2) return setError("Nama JVC minimal 2 karakter");
    setBusy(true);
    try {
      const body = { ...f, name: f.name.trim(), established_year: toNum(f.established_year) };
      await api.send(jvc ? "PUT" : "POST", jvc ? `/api/jvcs/${jvc.id}` : "/api/jvcs", body);
      onSaved();
    } catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); setBusy(false); }
  }
  return (
    <Modal title={jvc ? "Ubah JVC" : "Tambah JVC"} onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-4">
        {error && <Notice tone="error">{error}</Notice>}
        <Field label="Nama JVC"><input className="control" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label="Mitra"><input className="control" value={f.partner} onChange={(e) => setF({ ...f, partner: e.target.value })} /></Field>
        <Field label="Tahun pendirian"><input className="control" inputMode="numeric" value={f.established_year} onChange={(e) => setF({ ...f, established_year: e.target.value })} /></Field>
        <Field label="Keterangan"><textarea className="control" rows={3} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
        <div className="flex justify-end gap-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary" disabled={busy}>Simpan</Button></div>
      </form>
    </Modal>
  );
}

export default function JvcsPage() {
  const { canPortfolio } = useAuth();
  const state = useApi<JVC[]>("/api/jvcs");
  const [editing, setEditing] = useState<JVC | "new" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ask = useDialog();
  async function remove(j: JVC) {
    if ((await ask({ title: "Hapus JVC", message: `Hapus ${j.name}?`, confirmLabel: "Hapus" })) === null) return;
    try { await api.send("DELETE", `/api/jvcs/${j.id}`); setError(null); await state.reload(); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal menghapus"); }
  }
  return (
    <>
      <ActionTitle eyebrow="Portofolio" actions={canPortfolio && <Button variant="primary" onClick={() => setEditing("new")}>Tambah JVC</Button>}>Joint Venture Companies</ActionTitle>
      {error && <div className="mb-4"><Notice tone="error">{error}</Notice></div>}
      <Panel unit="Satu JVC dapat mengelola lebih dari satu proyek">
        <Async state={state}>
          {(rows) => (
            <DataTable<JVC>
              rows={rows}
              rowKey={(j) => j.id}
              empty="Belum ada JVC"
              columns={[
                { key: "name", label: "JVC", sortValue: (j) => j.name, render: (j) => <strong>{j.name}</strong> },
                { key: "partner", label: "Mitra", sortValue: (j) => j.partner, render: (j) => j.partner || "–" },
                { key: "year", label: "Berdiri", num: true, sortValue: (j) => j.established_year, render: (j) => j.established_year ?? "–" },
                { key: "n", label: "Proyek", num: true, sortValue: (j) => j.project_count, render: (j) => j.project_count },
                { key: "mw", label: "Kapasitas (MW)", num: true, sortValue: (j) => j.total_capacity_mw, render: (j) => fmt(j.total_capacity_mw, 1) },
                ...(canPortfolio ? [{ key: "act", label: "", render: (j: JVC) => (
                  <div className="flex justify-end gap-1"><Button small variant="quiet" onClick={() => setEditing(j)}>Ubah</Button><Button small variant="quiet" onClick={() => remove(j)}>Hapus</Button></div>
                ) }] : []),
              ]}
            />
          )}
        </Async>
      </Panel>
      {editing && <JvcForm jvc={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); void state.reload(); }} />}
    </>
  );
}
