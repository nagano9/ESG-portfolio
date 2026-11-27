"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { BrandLogo } from "@/components/ds";
import { Button, Field, Notice } from "@/components/ui";
import { api } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.login(email.trim(), password);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gagal masuk");
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      {/* Bidang navy dengan line-art energi — tekstur merek dari design system */}
      <div className="relative hidden overflow-hidden text-white lg:block" style={{ background: "var(--gradient-navy)" }}>
        <div className="relative z-10 flex h-full flex-col justify-between p-14">
          <BrandLogo tone="white" width={250} />
          <div>
            <div style={{ width: 120, height: 3, background: "var(--yellow-bright)" }} />
            <h1 className="mt-6 font-bold" style={{ fontSize: 54, lineHeight: "var(--lh-tight)", letterSpacing: "var(--ls-display)" }}>
              Green<br />Portfolio
            </h1>
            <p className="mt-5 text-navy-25" style={{ font: "var(--type-lead)", maxWidth: "30ch" }}>
              Manajemen portofolio ESG dan investasi energi terbarukan
            </p>
          </div>
          <div className="text-navy-25" style={{ font: "var(--type-footer)" }}>www.ptplnnr.com</div>
        </div>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/assets/deco-lineart-energy.png" alt="" className="pointer-events-none absolute inset-x-0 bottom-0 w-full max-w-none opacity-50"
          style={{ mixBlendMode: "screen", maskImage: "linear-gradient(to top, black 55%, transparent 100%)" }} />
      </div>

      <div className="flex flex-col">
        <div className="flex flex-1 items-center justify-center px-6 py-12">
          <form onSubmit={submit} className="grid w-full max-w-sm gap-5">
            <BrandLogo width={210} className="lg:hidden" />
            <div>
              <h2 className="text-navy" style={{ font: "var(--type-section)" }}>Masuk</h2>
              <p className="mt-1 text-[15px] text-navy-75">Gunakan akun yang diberikan administrator.</p>
            </div>
            {error && <Notice tone="error">{error}</Notice>}
            <Field label="Email">
              <input className="control" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Kata sandi">
              <input className="control" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <Button type="submit" variant="primary" disabled={busy}>{busy ? "Memproses…" : "Masuk"}</Button>
          </form>
        </div>
        <div style={{ height: 6, background: "var(--gradient-energy)" }} />
      </div>
    </div>
  );
}
