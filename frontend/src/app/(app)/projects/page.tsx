"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { ActionTitle, StatusPill, statusTone } from "@/components/ds";
import { ProjectForm } from "@/components/ProjectForm";
import { Async, Button, DataTable, Field, Notice, Panel } from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmt, fmtDate } from "@/lib/format";
import { STATUSES, STATUS_LABEL, TECHNOLOGIES, TECH_LABEL, type JVC, type Project } from "@/lib/types";

export default function ProjectsPage() {
  const router = useRouter();
  const { canPortfolio } = useAuth();
  const state = useApi<Project[]>("/api/projects");
  const jvcs = useApi<JVC[]>("/api/jvcs");
  const [q, setQ] = useState("");
  const [tech, setTech] = useState("");
  const [status, setStatus] = useState("");
  const [jvc, setJvc] = useState("");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return (state.data ?? []).filter((p) =>
      (!tech || p.technology === tech) && (!status || p.status === status) && (!jvc || String(p.jvc_id) === jvc) &&
      (!needle || [p.name, p.province, p.regency, p.jvc_name].some((v) => v.toLowerCase().includes(needle))));
  }, [state.data, q, tech, status, jvc]);
  const total = rows.reduce((a, p) => a + p.capacity_mw, 0);
  const filtered = Boolean(q || tech || status || jvc);

  async function exportCsv() {
    const qs = new URLSearchParams(Object.entries({ q, technology: tech, status, jvc_id: jvc }).filter(([, v]) => v));
    try { await api.download(`/api/projects/export.csv?${qs}`, "proyek-pln-nr.csv"); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal mengekspor"); }
  }

  return (
    <>
      <ActionTitle eyebrow="Portofolio" actions={<>
        <Button onClick={exportCsv}>Ekspor CSV</Button>
        {canPortfolio && <Button variant="primary" onClick={() => setAdding(true)}>Tambah Proyek</Button>}
      </>}>Proyek</ActionTitle>
      {error && <div className="mb-4"><Notice tone="error">{error}</Notice></div>}
      <Panel>
        <div className="no-print mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1.4fr_auto] lg:items-end">
          <Field label="Cari"><input className="control" placeholder="Nama, lokasi, atau JVC" value={q} onChange={(e) => setQ(e.target.value)} /></Field>
          <Field label="Teknologi">
            <select className="control" value={tech} onChange={(e) => setTech(e.target.value)}>
              <option value="">Semua</option>{TECHNOLOGIES.map((t) => <option key={t} value={t}>{TECH_LABEL[t]}</option>)}
            </select>
          </Field>
          <Field label="Status">
            <select className="control" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">Semua</option>{STATUSES.map((t) => <option key={t} value={t}>{STATUS_LABEL[t]}</option>)}
            </select>
          </Field>
          <Field label="JVC">
            <select className="control" value={jvc} onChange={(e) => setJvc(e.target.value)}>
              <option value="">Semua</option>{(jvcs.data ?? []).map((j) => <option key={j.id} value={j.id}>{j.name}</option>)}
            </select>
          </Field>
          <Button disabled={!filtered} onClick={() => { setQ(""); setTech(""); setStatus(""); setJvc(""); }}>Hapus filter</Button>
        </div>
        <Async state={state}>
          {() => (
            <>
              <div className="unit-line mb-3">{rows.length} proyek · {fmt(total, 1)} MW{filtered ? " (terfilter)" : ""}</div>
              <DataTable<Project>
                rows={rows}
                rowKey={(p) => p.id}
                onRowClick={(p) => router.push(`/projects/${p.id}`)}
                initialSort={{ key: "name", dir: 1 }}
                columns={[
                  { key: "name", label: "Proyek", sortValue: (p) => p.name, render: (p) => <Link href={`/projects/${p.id}`} className="font-bold !text-navy" onClick={(e) => e.stopPropagation()}>{p.name}</Link> },
                  { key: "jvc", label: "JVC", sortValue: (p) => p.jvc_name, render: (p) => <span className="text-[14px]">{p.jvc_name}</span> },
                  { key: "tech", label: "Teknologi", sortValue: (p) => p.technology, render: (p) => TECH_LABEL[p.technology] ?? p.technology },
                  { key: "loc", label: "Lokasi", sortValue: (p) => p.province, render: (p) => <>{p.province}{p.regency && <div className="text-[13px] text-navy-75">{p.regency}</div>}</> },
                  { key: "status", label: "Status", sortValue: (p) => p.status, render: (p) => <StatusPill tone={statusTone(p.status)}>{STATUS_LABEL[p.status]}</StatusPill> },
                  { key: "mw", label: "Kapasitas (MW)", num: true, sortValue: (p) => p.capacity_mw, render: (p) => fmt(p.capacity_mw, 1) },
                  { key: "eq", label: "Ekuitas (%)", num: true, sortValue: (p) => p.equity_share_pct, render: (p) => fmt(p.equity_share_pct, 0) },
                  { key: "cod", label: "COD", num: true, sortValue: (p) => p.cod_date, render: (p) => fmtDate(p.cod_date) },
                  { key: "ppa", label: "Tarif PPA (sen/kWh)", num: true, sortValue: (p) => p.ppa_tariff_usd_cent_kwh, render: (p) => fmt(p.ppa_tariff_usd_cent_kwh, 2) },
                ]}
              />
            </>
          )}
        </Async>
      </Panel>
      {adding && <ProjectForm onClose={() => setAdding(false)} onSaved={(p) => router.push(`/projects/${p.id}`)} />}
    </>
  );
}
