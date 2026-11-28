export type Verdict = "FLAGGED" | "REVIEW" | "SAFE";
export const VERDICTS: Verdict[] = ["FLAGGED", "REVIEW", "SAFE"];

export const VERDICT_COLOR: Record<Verdict, string> = {
  FLAGGED: "#f43f5e",
  REVIEW: "#f59e0b",
  SAFE: "#10b981",
};

export type Filters = {
  start: string; // YYYY-MM-DD, inclusive
  end: string;
  verdicts: Verdict[];
  categories: string[];
};

export type Stats = {
  summary: { total: number; flagged: number; review: number; safe: number; flag_rate: number };
  daily: { day: string; verdict: Verdict; count: number }[];
  categories: { category: string; total_count: number; flagged_count: number; flag_rate_pct: number }[];
  fp_rate: { day: string; cleared: number; resolved: number; fp_rate_pct: number }[];
  sources: { source: string; count: number }[];
};

export type ContentEvent = {
  content_id: string;
  s3_key: string;
  verdict: Verdict;
  category: string;
  confidence: number;
  source: string;
  action: string;
  uploader_id: string | null;
  file_type: string | null;
  file_size: number | null;
  uploaded_at: string;
  reasoning: string;
  review_outcome: "cleared" | "confirmed" | null;
};

export type UploadResult = { bucket: string; s3_key: string; size: number };

// ── Errors ───────────────────────────────────────────────────────────────────
// Users only ever see these plain messages. Technical detail goes to the console for developers.

export const GENERIC_ERROR = "Something went wrong. Please try again in a moment.";
const OFFLINE_ERROR = "We can't reach AuditFlow right now. Check your connection and try again.";

/** An error whose message is safe to show to users. */
export class ApiError extends Error {}

/** Turn any thrown value into a message that's safe to show. */
export function userMessage(err: unknown): string {
  return err instanceof ApiError ? err.message : GENERIC_ERROR;
}

async function toApiError(res: Response): Promise<ApiError> {
  let detail: unknown;
  try {
    detail = (await res.json()).detail;
  } catch {
    /* non-JSON body */
  }
  console.error(`[AuditFlow] ${res.status} ${res.url}`, detail);
  // Our API returns plain-language string details; anything else (validation dumps,
  // upstream HTML, proxy errors) is replaced with a generic message.
  if (typeof detail === "string" && detail.length < 200) return new ApiError(detail);
  if (res.status === 413) return new ApiError("That file is too large. Please choose a smaller one.");
  return new ApiError(GENERIC_ERROR);
}

async function request(url: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(url, { cache: "no-store", ...init });
  } catch (err) {
    console.error(`[AuditFlow] network error ${url}`, err);
    throw new ApiError(OFFLINE_ERROR);
  }
  if (!res.ok) throw await toApiError(res);
  return res;
}

export async function fetchJson<T>(url: string): Promise<T> {
  return (await request(url)).json();
}

export function filterQuery(f: Filters, extra: Record<string, string> = {}): string {
  const q = new URLSearchParams({ start: f.start, end: f.end, ...extra });
  // Callers skip fetching when no verdict is selected (empty would mean "all" server-side).
  if (f.verdicts.length) q.set("verdict", f.verdicts.join(","));
  if (f.categories.length) q.set("category", f.categories.join(","));
  return q.toString();
}

export async function uploadMedia(file: File): Promise<UploadResult> {
  const body = new FormData();
  body.append("file", file);
  return (await request("/api/console/uploads", { method: "POST", body })).json();
}

export async function generateReport(type: "weekly" | "monthly"): Promise<{ blob: Blob; filename: string; id: string }> {
  const res = await request(`/api/console/reports/${type}`, { method: "POST" });
  const disposition = res.headers.get("content-disposition") ?? "";
  const filename = /filename="?([^"]+)"?/.exec(disposition)?.[1] ?? `auditflow-${type}-report.pdf`;
  return { blob: await res.blob(), filename, id: res.headers.get("x-report-id") ?? "" };
}

export function isoDate(d: Date): string {
  const tz = d.getTimezoneOffset() * 60_000;
  return new Date(d.getTime() - tz).toISOString().slice(0, 10);
}
