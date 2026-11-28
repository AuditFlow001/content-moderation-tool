import type { ReactNode } from "react";
import { userMessage, VERDICT_COLOR, type ContentEvent, type Verdict } from "@/lib/api";
import { AlertIcon, BanIcon, CheckIcon } from "../icons";

export const VERDICT_LABEL: Record<Verdict, string> = {
  SAFE: "Safe",
  REVIEW: "Needs review",
  FLAGGED: "Flagged",
};
export const VERDICT_ICON = { SAFE: CheckIcon, REVIEW: AlertIcon, FLAGGED: BanIcon } as const;

export const SOURCE_LABEL: Record<string, string> = {
  rekognition: "Quick scan",
  gpt4o: "Deep AI check",
  system: "System",
};

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-white/10 bg-[#0d111b] ${className}`}>{children}</div>;
}

export function CardTitle({ title, sub, action }: { title: string; sub?: string; action?: ReactNode }) {
  return (
    <div className="mb-4 flex items-start justify-between gap-3">
      <div>
        <h3 className="text-sm font-medium text-white">{title}</h3>
        {sub && <p className="mt-0.5 text-xs text-slate-500">{sub}</p>}
      </div>
      {action}
    </div>
  );
}

export function VerdictBadge({ verdict, size = "sm" }: { verdict: Verdict; size?: "sm" | "lg" }) {
  const color = VERDICT_COLOR[verdict];
  const Icon = VERDICT_ICON[verdict];
  const lg = size === "lg";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-medium ${lg ? "px-3 py-1 text-sm" : "px-2 py-0.5 text-xs"}`}
      style={{ color, backgroundColor: `${color}1a` }}
    >
      <Icon className={lg ? "h-4 w-4" : "h-3.5 w-3.5"} />
      {VERDICT_LABEL[verdict]}
    </span>
  );
}

export function Empty({ children, className = "h-40" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`flex items-center justify-center rounded-xl border border-dashed border-white/10 px-4 text-center text-sm text-slate-500 ${className}`}>
      {children}
    </div>
  );
}

export function ErrorNote({ error }: { error: unknown }) {
  return (
    <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-300">
      {userMessage(error)}
    </div>
  );
}

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <span
      className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${className}`}
      aria-label="Loading"
    />
  );
}

export function Segmented<T extends string | number>({
  options,
  value,
  onChange,
}: {
  options: readonly { value: T; label: ReactNode }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div role="tablist" className="inline-flex rounded-lg border border-white/10 bg-white/[0.03] p-0.5 text-sm">
      {options.map((o) => (
        <button
          key={String(o.value)}
          role="tab"
          aria-selected={o.value === value}
          onClick={() => onChange(o.value)}
          className={`rounded-md px-3 py-1 transition ${
            o.value === value ? "bg-white/10 text-white" : "text-slate-400 hover:text-slate-200"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function fileName(s3Key: string) {
  const base = s3Key.split("/").pop() ?? s3Key;
  return base.replace(/^[0-9a-f]{32}_/, "");
}

export function timeAgo(iso: string) {
  const s = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

// Reasoning text is shown to users. Older rows may hold raw technical errors or
// engine-formatted strings, so map those to plain language here.
const TECHNICAL = /error code|traceback|exception|parse error|api key|errno|\{'error'|status code/i;
const REKOG_LEGACY = /^Rekognition detected '(.+)' \(confidence=([\d.]+)%\)$/;

export function friendlyReason(e: Pick<ContentEvent, "reasoning" | "verdict">): string {
  const r = (e.reasoning ?? "").trim();
  if (!r) return e.verdict === "SAFE" ? "No harmful content was detected." : "No details available.";
  const legacy = REKOG_LEGACY.exec(r);
  if (legacy) return `Detected “${legacy[1]}” (${Math.round(Number(legacy[2]))}% confident).`;
  if (r === "Rekognition found no moderation labels") return "No harmful content was detected.";
  if (/^Frame extraction produced no output/.test(r)) return "We couldn't read this file, so it was sent for human review.";
  if (TECHNICAL.test(r)) return "The detailed AI check couldn't be completed, so this file was sent for human review.";
  return r;
}
