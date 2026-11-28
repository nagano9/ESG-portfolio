"use client";
import { useState } from "react";
import { ActionTitle, MetricTiles, SourceFooter, StatusPill } from "@/components/ds";
import { useDialog } from "@/components/Dialog";
import { Async, Button, DataTable, Notice, Panel, Tabs } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { ROLE_LABEL, type ApprovalItem, type Approvals } from "@/lib/types";

const STATUS: Record<ApprovalItem["status"], { tone: "ok" | "watch" | "act"; label: string }> = {
  pending: { tone: "watch", label: "Menunggu" }, approved: { tone: "ok", label: "Disetujui" },
  rejected: { tone: "act", label: "Ditolak" }, cancelled: { tone: "act", label: "Dibatalkan" },
};
const when = (iso: string) => new Date(iso).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" });
const show = (v: unknown) => (v === null || v === undefined || v === "" ? "–" : typeof v === "boolean" ? (v ? "ya" : "tidak") : String(v));

export default function ApprovalsPage() {
  const [tab, setTab] = useState<"pending" | "all">("pending");
  const state = useApi<Approvals>(`/api/approvals?status=${tab}`);
  const [msg, setMsg] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const ask = useDialog();
  async function act(item: ApprovalItem, verb: "approve" | "reject" | "cancel") {
    const note = await ask(
      verb === "reject" ? { title: "Tolak Pengajuan", message: item.summary, reason: "required", reasonLabel: "Alasan penolakan", confirmLabel: "Tolak" }
      : verb === "approve" ? { title: "Setujui Pengajuan", message: `${item.summary}. Perubahan langsung berlaku dan tercatat atas nama pengaju.`, reason: "optional", reasonLabel: "Catatan", confirmLabel: "Setujui" }
      : { title: "Batalkan Pengajuan", message: item.summary, confirmLabel: "Batalkan pengajuan" });
    if (note === null) return;
    try {
      await api.send("POST", `/api/approvals/${item.id}/${verb}`, { note });
      setMsg({ tone: "success", text: { approve: "Pengajuan disetujui dan perubahan diterapkan.", reject: "Pengajuan ditolak.", cancel: "Pengajuan dibatalkan." }[verb] });
      await state.reload();
    } catch (e) { setMsg({ tone: "error", text: e instanceof Error ? e.message : "Gagal memproses" }); }
  }

  return (
    <>
      <ActionTitle eyebrow="Data">Persetujuan Perubahan</ActionTitle>
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "pending", label: "Menunggu" }, { id: "all", label: "Semua Riwayat" }]} />
      {msg && <div className="mb-4"><Notice tone={msg.tone}>{msg.text}</Notice></div>}
      <Async state={state}>
        {(d) => (
          <div className="grid gap-5">
            {!d.approval_required && <Notice>Maker-checker sedang dinonaktifkan (APPROVAL_REQUIRED=false): perubahan langsung berlaku tanpa persetujuan.</Notice>}
            <MetricTiles tiles={[
              { label: "Menunggu persetujuan Anda", value: d.pending_for_me, unit: "pengajuan", highlight: true },
              { label: "Total menunggu", value: d.pending_total, unit: "pengajuan", note: "Termasuk pengajuan Anda sendiri" },
            ]} />
            <Panel>
              <DataTable<ApprovalItem> rows={d.items} rowKey={(i) => i.id} empty={tab === "pending" ? "Tidak ada pengajuan yang menunggu" : "Belum ada pengajuan"} columns={[
                { key: "t", label: "Diajukan", render: (i) => <><span className="num whitespace-nowrap text-[14px]">{when(i.requested_at)}</span><div className="text-[13px] text-navy-75">{i.requested_by}</div></> },
                { key: "a", label: "Perubahan", render: (i) => <><strong>{i.action_label}</strong><div className="text-[14px]">{i.summary}</div></> },
                { key: "c", label: "Dari → Ke", render: (i) => (
                  <div className="num grid gap-0.5 text-[13px] leading-snug text-navy-75">
                    {i.changes ? Object.entries(i.changes).slice(0, 6).map(([k, v]) => <div key={k}>{k}: {show(v.dari)} → <strong className="text-navy">{show(v.ke)}</strong></div>) : "–"}
                  </div>
                ) },
                { key: "s", label: "Status", render: (i) => <><StatusPill tone={STATUS[i.status].tone}>{STATUS[i.status].label}</StatusPill>{i.reviewed_by && <div className="mt-1 text-[12px] text-navy-75">{i.reviewed_by} · {when(i.reviewed_at!)}{i.review_note ? ` · ${i.review_note}` : ""}</div>}</> },
                { key: "x", label: "", render: (i) => (
                  <div className="flex justify-end gap-1.5">
                    {i.can_review && <><Button small variant="primary" onClick={() => act(i, "approve")}>Setujui</Button><Button small onClick={() => act(i, "reject")}>Tolak</Button></>}
                    {i.can_cancel && <Button small variant="quiet" onClick={() => act(i, "cancel")}>Batalkan</Button>}
                    {i.status === "pending" && !i.can_review && !i.can_cancel && <span className="text-[13px] text-navy-75">Wewenang: {i.reviewer_roles.map((r) => ROLE_LABEL[r]).join(", ")}</span>}
                  </div>
                ) },
              ]} />
              <SourceFooter note="Wajib disetujui pengguna lain: faktor emisi, asumsi Scope 1/2/3, data produksi (form dan impor), dan penghapusan proyek. Pengaju tidak dapat menyetujui pengajuannya sendiri, termasuk Admin. Data lain (proyek, target, finansial, metrik, risiko) langsung berlaku, tercatat di audit log, dan dibekukan saat periode dikunci." />
            </Panel>
          </div>
        )}
      </Async>
    </>
  );
}
