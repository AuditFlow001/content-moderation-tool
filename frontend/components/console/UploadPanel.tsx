"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, fetchJson, uploadMedia, type ContentEvent, type UploadResult } from "@/lib/api";
import { FilmIcon, ImageIcon, UploadIcon } from "../icons";
import { Card, ErrorNote, SOURCE_LABEL, Spinner, VerdictBadge, fileName, friendlyReason, timeAgo } from "./ui";

const ACCEPT = "video/mp4,image/jpeg,image/png";
const ALLOWED = new Set(ACCEPT.split(","));
const MAX_BYTES = 200 * 1024 * 1024;
const POLL_MS = 3_000;
const POLL_TIMEOUT_MS = 3 * 60_000;

type Phase =
  | { kind: "idle" }
  | { kind: "uploading" }
  | { kind: "processing"; upload: UploadResult; since: number }
  | { kind: "done"; event: ContentEvent }
  | { kind: "timeout"; upload: UploadResult }
  | { kind: "error"; error: unknown };

const formatSize = (b: number) => (b < 1024 * 1024 ? `${(b / 1024).toFixed(0)} KB` : `${(b / 1024 / 1024).toFixed(1)} MB`);

export default function UploadPanel({ latest, onProcessed }: { latest?: ContentEvent; onProcessed: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>({ kind: "idle" });
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  // Poll for the agent's verdict once the object is in S3.
  useEffect(() => {
    if (phase.kind !== "processing") return;
    let cancelled = false;
    const id = setInterval(async () => {
      try {
        const res = await fetchJson<{ event: ContentEvent | null }>(
          `/api/console/uploads/result?s3_key=${encodeURIComponent(phase.upload.s3_key)}`,
        );
        if (cancelled) return;
        if (res.event) {
          setPhase({ kind: "done", event: res.event });
          onProcessed();
        } else if (Date.now() - phase.since > POLL_TIMEOUT_MS) {
          setPhase({ kind: "timeout", upload: phase.upload });
        }
      } catch {
        /* transient: keep polling */
      }
    }, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [phase, onProcessed]);

  const pick = (f: File | undefined) => {
    if (!f) return;
    if (!ALLOWED.has(f.type)) return setPhase({ kind: "error", error: new ApiError("Please choose a JPG, PNG or MP4 file.") });
    if (f.size > MAX_BYTES) return setPhase({ kind: "error", error: new ApiError("That file is larger than 200 MB. Please choose a smaller one.") });
    setFile(f);
    setPhase({ kind: "idle" });
  };

  const reset = () => {
    setFile(null);
    setPhase({ kind: "idle" });
    if (inputRef.current) inputRef.current.value = "";
  };

  const submit = async () => {
    if (!file) return;
    setPhase({ kind: "uploading" });
    try {
      setPhase({ kind: "processing", upload: await uploadMedia(file), since: Date.now() });
    } catch (error) {
      setPhase({ kind: "error", error });
    }
  };

  const busy = phase.kind === "uploading" || phase.kind === "processing";

  return (
    <Card className="grid overflow-hidden md:grid-cols-2">
      {/* Left: choose / preview */}
      <div className="border-b border-white/10 p-5 md:border-r md:border-b-0">
        {!file ? (
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              pick(e.dataTransfer.files[0]);
            }}
            className={`flex h-full min-h-64 w-full flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed px-4 text-center transition ${
              dragging ? "border-violet-400 bg-violet-400/10" : "border-white/10 hover:border-white/25 hover:bg-white/[0.02]"
            }`}
          >
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-violet-500/15 text-violet-300">
              <UploadIcon className="h-7 w-7" />
            </span>
            <span className="font-medium text-white">Drop a file here</span>
            <span className="text-sm text-slate-500">
              or <span className="text-violet-300 underline-offset-2 hover:underline">browse</span> · JPG, PNG or MP4 up to 200 MB
            </span>
          </button>
        ) : (
          <div className="flex h-full flex-col gap-4">
            <div className="flex min-h-48 flex-1 items-center justify-center overflow-hidden rounded-xl bg-black">
              {preview &&
                (file.type.startsWith("image/") ? (
                  // eslint-disable-next-line @next/next/no-img-element -- local object URL preview
                  <img src={preview} alt="Preview" className="max-h-64 object-contain" />
                ) : (
                  <video src={preview} controls className="max-h-64 w-full" />
                ))}
            </div>
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/5 text-slate-400">
                {file.type.startsWith("video/") ? <FilmIcon className="h-5 w-5" /> : <ImageIcon className="h-5 w-5" />}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm text-slate-200">{file.name}</p>
                <p className="text-xs text-slate-500">{formatSize(file.size)}</p>
              </div>
              {!busy && (
                <button onClick={reset} className="text-sm text-slate-500 hover:text-white">
                  Change
                </button>
              )}
            </div>
            {(phase.kind === "idle" || phase.kind === "error") && (
              <button onClick={submit} className="w-full rounded-xl bg-white py-2.5 font-medium text-slate-950 transition hover:bg-slate-200">
                Check this file
              </button>
            )}
          </div>
        )}
        <input ref={inputRef} type="file" accept={ACCEPT} hidden onChange={(e) => pick(e.target.files?.[0])} />
      </div>

      {/* Right: progress / result */}
      <div className="flex flex-col p-5">
        {phase.kind === "error" && <ErrorNote error={phase.error} />}

        {(phase.kind === "uploading" || phase.kind === "processing") && (
          <div className="flex flex-1 flex-col justify-center">
            <p className="mb-5 text-sm font-medium text-white">Checking your file…</p>
            <Steps current={phase.kind === "uploading" ? 0 : 1} />
          </div>
        )}

        {phase.kind === "timeout" && (
          <div className="flex flex-1 flex-col justify-center text-sm">
            <p className="font-medium text-white">This is taking longer than usual</p>
            <p className="mt-1 text-slate-500">The result will show up in the content log once it&apos;s ready.</p>
          </div>
        )}

        {phase.kind === "done" && (
          <>
            <Result event={phase.event} heading="Result" />
            <button onClick={reset} className="mt-4 self-start text-sm text-violet-300 hover:text-violet-200">
              Check another file →
            </button>
          </>
        )}

        {(phase.kind === "idle" || phase.kind === "error") &&
          (latest ? (
            <div className={phase.kind === "error" ? "mt-4" : ""}>
              <Result event={latest} heading="Latest decision" />
            </div>
          ) : (
            <div className="flex flex-1 flex-col justify-center">
              <p className="mb-5 text-sm text-slate-500">What happens next:</p>
              <Steps current={-1} />
            </div>
          ))}
      </div>
    </Card>
  );
}

const STEPS = ["Upload", "AI scan", "Decision"];

function Steps({ current }: { current: number }) {
  return (
    <ol className="space-y-4">
      {STEPS.map((label, i) => {
        const done = i < current;
        const active = i === current;
        return (
          <li key={label} className="flex items-center gap-3 text-sm">
            <span
              className={`flex h-7 w-7 items-center justify-center rounded-full border text-xs ${
                done
                  ? "border-emerald-400/50 bg-emerald-400/15 text-emerald-300"
                  : active
                    ? "border-violet-400/60 text-violet-300"
                    : "border-white/10 text-slate-600"
              }`}
            >
              {done ? "✓" : active ? <Spinner className="h-3.5 w-3.5" /> : i + 1}
            </span>
            <span className={done || active ? "text-slate-200" : "text-slate-500"}>{label}</span>
          </li>
        );
      })}
    </ol>
  );
}

function Result({ event, heading }: { event: ContentEvent; heading: string }) {
  return (
    <div>
      <div className="flex items-center justify-between">
        <p className="text-xs uppercase tracking-wider text-slate-500">{heading}</p>
        <span className="text-xs text-slate-500">{timeAgo(event.uploaded_at)}</span>
      </div>
      <div className="mt-3">
        <VerdictBadge verdict={event.verdict} size="lg" />
      </div>
      <p className="mt-3 truncate text-sm text-slate-400">{fileName(event.s3_key)}</p>
      <p className="mt-3 text-[15px] leading-relaxed text-slate-200">{friendlyReason(event)}</p>
      <dl className="mt-5 grid grid-cols-3 gap-3 border-t border-white/5 pt-4 text-sm">
        <Stat label="Category" value={event.category === "none" ? "—" : event.category} />
        <Stat label="Confidence" value={`${Math.round(event.confidence * 100)}%`} />
        <Stat label="Checked by" value={SOURCE_LABEL[event.source] ?? event.source} />
      </dl>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-0.5 truncate capitalize text-slate-200">{value}</dd>
    </div>
  );
}
