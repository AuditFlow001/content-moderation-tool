"use client";

import { useEffect, useRef, useState } from "react";
import { generateReport, userMessage } from "@/lib/api";
import { DownloadIcon, FileTextIcon } from "../icons";
import { Spinner } from "./ui";

type ReportType = "weekly" | "monthly";

export default function ReportMenu() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState<ReportType | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const run = async (type: ReportType) => {
    setBusy(type);
    setError(null);
    try {
      const { blob, filename } = await generateReport(type);
      const url = URL.createObjectURL(blob);
      const a = Object.assign(document.createElement("a"), { href: url, download: filename });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setOpen(false);
    } catch (e) {
      setError(userMessage(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-1.5 text-sm text-slate-200 hover:bg-white/10"
      >
        <FileTextIcon className="h-4 w-4" /> Report
      </button>
      {open && (
        <div className="absolute right-0 mt-2 w-64 rounded-xl border border-white/10 bg-[#0d111b] p-1.5 shadow-2xl">
          <p className="px-3 pt-2 pb-1 text-xs text-slate-500">Download a compliance PDF</p>
          {([
            ["weekly", "Last 7 days"],
            ["monthly", "This month"],
          ] as const).map(([type, label]) => (
            <button
              key={type}
              onClick={() => run(type)}
              disabled={busy !== null}
              className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm text-slate-200 hover:bg-white/5 disabled:opacity-60"
            >
              {label}
              {busy === type ? <Spinner className="h-3.5 w-3.5" /> : <DownloadIcon className="h-4 w-4 text-slate-500" />}
            </button>
          ))}
          {error && <p className="px-3 py-2 text-xs text-rose-300">{error}</p>}
        </div>
      )}
    </div>
  );
}
