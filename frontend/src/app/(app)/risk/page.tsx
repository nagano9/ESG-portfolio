"use client";
import Link from "next/link";
import { useState } from "react";
import { ActionTitle, MetricTiles, ProgressBar, RISK_LABEL, SourceFooter, StatusPill, riskTone } from "@/components/ds";
import { Async, Button, DataTable, Field, Loading, Modal, Notice, Panel } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmt, fmtDate } from "@/lib/format";
import type { Checklist, RiskOverview } from "@/lib/types";

interface Meta { hazards: Record<string, string>; principles: { code: string; title: string; description: string }[] }
const SCORE_LABEL = ["", "1 · Rendah", "2 · Sedang", "3 · Tinggi"];
const CHECK: Record<string, { label: string; tone: "ok" | "watch" | "act" | null }> = {
  full: { label: "Lengkap", tone: "ok" }, partial: { label: "Sebagian", tone: "watch" }, none: { label: "Belum", tone: "act" }, na: { label: "Tidak berlaku", tone: null },
};

/** Sama persis dengan backend/app/services/risk.py — dipakai untuk pratinjau sebelum simpan. */
function score(h: Record<string, number>): { score: number; level: string } {
  const v = Object.values(h);
  const s = v.reduce((a, b) => a + b, 0) / v.length;
  let level = s < 1.67 ? "Low" : s < 2.34 ? "Medium" : "High";
  const threes = v.filter((x) => x === 3).length;
  if (threes >= 2) level = "High"; else if (threes === 1 && level === "Low") level = "Medium";
  return { score: s, level };
}

function RiskForm({ row, meta, onClose, onSaved }: { row: RiskOverview; meta: Meta; onClose: () => void; onSaved: () => void }) {
  const [hz, setHz] = useState<Record<string, number>>(Object.fromEntries(Object.keys(meta.hazards).map((k) => [k, row.hazards?.[k] ?? 1])));
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const r = score(hz);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await api.send("POST", "/api/risk/assessments", { project_id: row.project_id, assessed_on: date, hazards: hz, notes }); onSaved(); }
    catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); }
  }
  return (
    <Modal title={`Penilaian Risiko Fisik · ${row.project_name}`} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Notice tone="error">{error}</Notice></div>}
        {Object.entries(meta.hazards).map(([k, label]) => (
          <Field key={k} label={label}>
            <select className="control" value={hz[k]} onChange={(e) => setHz({ ...hz, [k]: Number(e.target.value) })}>
              {[1, 2, 3].map((n) => <option key={n} value={n}>{SCORE_LABEL[n]}</option>)}
            </select>
          </Field>
        ))}
        <Field label="Tanggal penilaian"><input className="control" type="date" required value={date} onChange={(e) => setDate(e.target.value)} /></Field>
        <Field label="Catatan dan dasar penilaian" className="sm:col-span-2"><textarea className="control" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
        <div className="flex flex-wrap items-center justify-between gap-3 bg-paper px-4 py-3 sm:col-span-2">
          <span className="text-[14px] text-navy">Hasil: skor rata-rata <strong className="num">{fmt(r.score, 2)}</strong></span>
          <StatusPill tone={riskTone(r.level)}>Risiko {RISK_LABEL[r.level]}</StatusPill>
        </div>
        <div className="flex justify-end gap-2 sm:col-span-2"><Button onClick={onClose}>Batal</Button><Button type="submit" variant="primary">Simpan Penilaian</Button></div>
      </form>
    </Modal>
  );
}

function ChecklistModal({ projectId, canEdit, onClose, onSaved }: { projectId: number; canEdit: boolean; onClose: () => void; onSaved: () => void }) {
  const state = useApi<Checklist>(`/api/risk/checklist/${projectId}`);
  const [draft, setDraft] = useState<Checklist | null>(null);
  const [error, setError] = useState<string | null>(null);
  const c = draft ?? state.data;
  const setItem = (code: string, patch: Partial<Checklist["items"][number]>) => c && setDraft({ ...c, items: c.items.map((i) => (i.code === code ? { ...i, ...patch } : i)) });
  async function save() {
    if (!c) return;
    const missing = c.items.find((i) => i.status === "full" && !i.evidence.trim());
    if (missing) return setError(`${missing.code} ditandai Lengkap tetapi belum mencantumkan bukti atau rujukan dokumen`);
    try { await api.send("PUT", `/api/risk/checklist/${projectId}`, { es_category: c.es_category, items: c.items.map(({ code, status, evidence }) => ({ code, status, evidence })) }); onSaved(); }
    catch (err) { setError(err instanceof Error ? err.message : "Gagal menyimpan"); }
  }
  return (
    <Modal title={`Uji Tuntas ESG · ${c?.project_name ?? ""}`} onClose={onClose} wide>
      {state.error ? <Notice tone="error">{state.error}</Notice> : !c ? <Loading /> : (
        <div className="grid gap-4">
          {error && <Notice tone="error">{error}</Notice>}
          <Field label="Kategori lingkungan dan sosial (EP1)" hint="A: dampak signifikan · B: dampak terbatas · C: dampak minimal">
            <select className="control sm:!w-64" disabled={!canEdit} value={c.es_category ?? ""} onChange={(e) => setDraft({ ...c, es_category: e.target.value || null })}>
              <option value="">Belum ditetapkan</option><option>A</option><option>B</option><option>C</option>
            </select>
          </Field>
          <div className="grid">
            {c.items.map((i) => (
              <div key={i.code} className="grid gap-x-4 gap-y-2 border-t border-line py-3 sm:grid-cols-[1fr_170px]">
                <div>
                  <div className="text-[15px] font-bold text-navy"><span className="num">{i.code}</span> · {i.title}</div>
                  <div className="text-[13px] leading-snug text-navy-75">{i.description}</div>
                </div>
                <select className="control" aria-label={`Status ${i.code}`} disabled={!canEdit} value={i.status} onChange={(e) => setItem(i.code, { status: e.target.value })}>
                  {Object.entries(CHECK).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
                </select>
                <input className="control sm:col-span-2" aria-label={`Bukti ${i.code}`} placeholder="Bukti atau rujukan dokumen" disabled={!canEdit} value={i.evidence} onChange={(e) => setItem(i.code, { evidence: e.target.value })} />
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2"><Button onClick={onClose}>{canEdit ? "Batal" : "Tutup"}</Button>{canEdit && <Button variant="primary" onClick={save}>Simpan Checklist</Button>}</div>
        </div>
      )}
    </Modal>
  );
}

export default function RiskPage() {
  const { canEsg } = useAuth();
  const state = useApi<RiskOverview[]>("/api/risk/overview");
  const meta = useApi<Meta>("/api/risk/hazards");
  const [assess, setAssess] = useState<RiskOverview | null>(null);
  const [check, setCheck] = useState<number | null>(null);
  const done = () => { setAssess(null); setCheck(null); void state.reload(); };
  return (
    <>
      <ActionTitle eyebrow="ESG">Risiko Iklim dan Uji Tuntas ESG</ActionTitle>
      <Async state={state}>
        {(rows) => {
          const count = (l: string) => rows.filter((r) => r.risk_level === l).length;
          const full = rows.reduce((a, r) => a + r.checklist_full, 0), app = rows.reduce((a, r) => a + r.checklist_applicable, 0);
          return (
            <div className="grid gap-5">
              <MetricTiles tiles={[
                { label: "Risiko fisik tinggi", value: count("High"), unit: "proyek", highlight: true, note: rows.filter((r) => r.risk_level === "High").map((r) => r.project_name).join(", ") || "Tidak ada" },
                { label: "Risiko fisik sedang", value: count("Medium"), unit: "proyek" },
                { label: "Risiko fisik rendah", value: count("Low"), unit: "proyek", note: `${rows.filter((r) => !r.risk_level).length} proyek belum dinilai` },
                { label: "Kelengkapan checklist ESG", value: app ? fmt((full / app) * 100, 0) : "–", unit: "%", note: `${full} dari ${app} prinsip berstatus lengkap` },
              ]} />
              <Panel title="Risiko dan Kelengkapan per Proyek">
                <DataTable<RiskOverview> rows={rows} rowKey={(r) => r.project_id} initialSort={{ key: "score", dir: -1 }} columns={[
                  { key: "p", label: "Proyek", sortValue: (r) => r.project_name, render: (r) => <Link href={`/projects/${r.project_id}`} className="font-bold !text-navy">{r.project_name}</Link> },
                  { key: "cat", label: "Kategori L&S", sortValue: (r) => r.es_category, render: (r) => r.es_category ?? "–" },
                  { key: "lvl", label: "Risiko fisik", sortValue: (r) => r.risk_score, render: (r) => (r.risk_level ? <StatusPill tone={riskTone(r.risk_level)}>{RISK_LABEL[r.risk_level]}</StatusPill> : "Belum dinilai") },
                  { key: "score", label: "Skor", num: true, sortValue: (r) => r.risk_score, render: (r) => fmt(r.risk_score, 2) },
                  { key: "top", label: "Bahaya berskor 3", render: (r) => <span className="text-[14px]">{r.hazards ? Object.entries(r.hazards).filter(([, v]) => v === 3).map(([k]) => meta.data?.hazards[k]?.split(" dan ")[0] ?? k).join(", ") || "–" : "–"}</span> },
                  { key: "date", label: "Dinilai", num: true, sortValue: (r) => r.assessed_on, render: (r) => fmtDate(r.assessed_on) },
                  { key: "chk", label: "Checklist Equator Principles", sortValue: (r) => r.checklist_full / (r.checklist_applicable || 1), render: (r) => <div className="min-w-44"><ProgressBar percent={(r.checklist_full / (r.checklist_applicable || 1)) * 100} label={`${r.checklist_full} lengkap · ${r.checklist_partial} sebagian`} display={`${r.checklist_full}/${r.checklist_applicable}`} /></div> },
                  { key: "a", label: "", render: (r) => <div className="flex justify-end gap-1">{canEsg && <Button small variant="quiet" disabled={!meta.data} onClick={() => setAssess(r)}>Nilai risiko</Button>}<Button small variant="quiet" onClick={() => setCheck(r.project_id)}>Checklist</Button></div> },
                ]} />
                <SourceFooter source="Penilaian manual ESG Analyst; checklist mengacu pada sepuluh prinsip Equator Principles EP4 (2020)."
                  note="Skor risiko = rata-rata skor tujuh bahaya fisik (1 rendah, 2 sedang, 3 tinggi). Rendah di bawah 1,67; Sedang 1,67 sampai di bawah 2,34; Tinggi mulai 2,34. Satu bahaya berskor 3 menaikkan level minimal ke Sedang; dua atau lebih menaikkannya ke Tinggi. Ini penyaringan awal, bukan pengganti kajian risiko iklim terperinci." />
              </Panel>
              <Notice>Skala status memakai tiga langkah dengan glyph (▲ rendah, ● sedang, ▼ tinggi) karena design system PLN NR tidak memiliki warna peringatan merah.</Notice>
            </div>
          );
        }}
      </Async>
      {assess && meta.data && <RiskForm row={assess} meta={meta.data} onClose={() => setAssess(null)} onSaved={done} />}
      {check !== null && <ChecklistModal projectId={check} canEdit={canEsg} onClose={() => setCheck(null)} onSaved={done} />}
    </>
  );
}
