"use client";
import { useRef, useState } from "react";
import { api, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmt, fmtDate } from "@/lib/format";
import { useDialog } from "./Dialog";
import { EmptyDataState } from "./ds";
import { Button, DataTable, Notice, Panel } from "./ui";

interface Item { id: number; filename: string; size: number; note: string; uploaded_by: string; uploaded_at: string }

/** Dokumen bukti yang menempel pada satu entitas (proyek, JVC, atau korporat). */
export function Attachments({ entity, entityId = 0, title = "Dokumen Bukti" }: { entity: "project" | "jvc" | "corporate"; entityId?: number; title?: string }) {
  const { user, isAdmin } = useAuth();
  const ask = useDialog();
  const state = useApi<Item[]>(`/api/attachments?entity=${entity}&entity_id=${entityId}`);
  const input = useRef<HTMLInputElement>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const canUpload = user.role !== "viewer";

  async function upload() {
    const file = input.current?.files?.[0];
    if (!file) return setError("Pilih berkas terlebih dahulu");
    if (!note.trim()) return setError("Isi keterangan: angka atau periode apa yang dibuktikan berkas ini");
    setBusy(true);
    setError(null);
    try {
      await api.upload("/api/attachments", file, { entity, entity_id: String(entityId), note: note.trim() });
      setNote("");
      if (input.current) input.current.value = "";
      await state.reload();
    } catch (e) { setError(e instanceof Error ? e.message : "Gagal mengunggah"); }
    finally { setBusy(false); }
  }
  async function remove(a: Item) {
    if ((await ask({ title: "Hapus Lampiran", message: `Hapus ${a.filename}? Berkas tidak dapat dikembalikan.`, confirmLabel: "Hapus" })) === null) return;
    try { await api.send("DELETE", `/api/attachments/${a.id}`); await state.reload(); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal menghapus"); }
  }

  return (
    <Panel title={title} unit="PDF, Excel, Word, gambar; maksimal 10 MB per berkas">
      {error && <div className="mb-4"><Notice tone="error">{error}</Notice></div>}
      {canUpload && (
        <div className="no-print mb-5 grid items-end gap-3 border border-dashed border-context-2 bg-paper p-4 md:grid-cols-[1.2fr_1.6fr_auto]">
          <input ref={input} type="file" aria-label="Berkas bukti" accept=".pdf,.xlsx,.xls,.csv,.docx,.doc,.pptx,.png,.jpg,.jpeg,.txt"
            className="min-w-0 text-[14px] text-navy file:mr-3 file:h-10 file:cursor-pointer file:border file:border-solid file:border-navy-25 file:bg-white file:px-4 file:font-semibold file:text-navy" />
          <input className="control" placeholder="Keterangan, mis. Laporan operasi Okt 2026 (dasar produksi)" value={note} onChange={(e) => setNote(e.target.value)} aria-label="Keterangan berkas" />
          <Button variant="primary" disabled={busy} onClick={upload}>{busy ? "Mengunggah…" : "Unggah"}</Button>
        </div>
      )}
      {state.data && state.data.length === 0 ? <EmptyDataState label="Belum ada dokumen bukti" reason="Unggah dokumen sumber agar setiap angka dapat ditelusuri." /> : (
        <DataTable<Item> rows={state.data ?? []} rowKey={(a) => a.id} empty="Memuat…" columns={[
          { key: "f", label: "Berkas", render: (a) => <button className="dim text-left font-bold text-signal-ink" onClick={() => api.download(`/api/attachments/${a.id}`, a.filename).catch((e) => setError(e.message))}>{a.filename}</button> },
          { key: "n", label: "Keterangan", render: (a) => <span className="text-[14px]">{a.note || "–"}</span> },
          { key: "s", label: "Ukuran", num: true, render: (a) => `${fmt(a.size / 1024, 0)} KB` },
          { key: "u", label: "Diunggah", render: (a) => <span className="text-[13px] text-navy-75">{a.uploaded_by} · {fmtDate(a.uploaded_at)}</span> },
          ...(canUpload ? [{ key: "x", label: "", render: (a: Item) => (isAdmin || a.uploaded_by === user.email ? <div className="text-right"><Button small variant="quiet" onClick={() => remove(a)}>Hapus</Button></div> : null) }] : []),
        ]} />
      )}
    </Panel>
  );
}
