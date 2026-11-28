"use client";
import { createContext, useCallback, useContext, useRef, useState } from "react";
import { Button, Field, Modal, Notice } from "./ui";

export interface AskOptions {
  title: string;
  message: string;
  confirmLabel?: string;
  /** "required": tombol konfirmasi baru aktif setelah alasan diisi */
  reason?: "required" | "optional";
  reasonLabel?: string;
  minLength?: number;
}
type Ask = (o: AskOptions) => Promise<string | null>;
const Ctx = createContext<Ask | null>(null);

/** Dialog konfirmasi milik aplikasi (pengganti window.confirm/prompt), dibangun dari Modal.
 *  Mengembalikan teks alasan ("" bila tanpa alasan) atau null bila dibatalkan. */
export function DialogProvider({ children }: { children: React.ReactNode }) {
  const [opts, setOpts] = useState<AskOptions | null>(null);
  const [reason, setReason] = useState("");
  const resolver = useRef<((v: string | null) => void) | null>(null);
  const ask = useCallback<Ask>((o) => new Promise((resolve) => { resolver.current = resolve; setReason(""); setOpts(o); }), []);
  const close = (v: string | null) => { resolver.current?.(v); resolver.current = null; setOpts(null); };
  const min = opts?.reason === "required" ? (opts.minLength ?? 5) : 0;
  return (
    <Ctx.Provider value={ask}>
      {children}
      {opts && (
        <Modal title={opts.title} onClose={() => close(null)}>
          <form className="grid gap-4" onSubmit={(e) => { e.preventDefault(); if (reason.trim().length >= min) close(reason.trim()); }}>
            <Notice>{opts.message}</Notice>
            {opts.reason && (
              <Field label={opts.reasonLabel ?? "Alasan"} hint={opts.reason === "required" ? `Wajib, minimal ${min} karakter` : "Opsional"}>
                <textarea className="control" rows={3} autoFocus value={reason} onChange={(e) => setReason(e.target.value)} />
              </Field>
            )}
            <div className="flex justify-end gap-2">
              <Button onClick={() => close(null)}>Batal</Button>
              <Button type="submit" variant="primary" disabled={reason.trim().length < min}>{opts.confirmLabel ?? "Lanjutkan"}</Button>
            </div>
          </form>
        </Modal>
      )}
    </Ctx.Provider>
  );
}

export function useDialog(): Ask {
  const v = useContext(Ctx);
  if (!v) throw new Error("useDialog harus dipakai di dalam DialogProvider");
  return v;
}
