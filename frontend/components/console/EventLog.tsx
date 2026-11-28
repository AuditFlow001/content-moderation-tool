"use client";

import { Fragment, useState } from "react";
import useSWR from "swr";
import { fetchJson, filterQuery, type ContentEvent, type Filters, type Verdict } from "@/lib/api";
import { FilmIcon, ImageIcon } from "../icons";
import { Card, Empty, ErrorNote, SOURCE_LABEL, Segmented, Spinner, VerdictBadge, fileName, friendlyReason, timeAgo } from "./ui";

const TABS = [
  { value: "ALL", label: "All" },
  { value: "FLAGGED", label: "Flagged" },
  { value: "REVIEW", label: "Needs review" },
  { value: "SAFE", label: "Safe" },
] as const;

const PAGE = 25;

export default function EventLog({
  filters,
  refreshMs,
  tab,
  onTab,
  category,
  onClearCategory,
}: {
  filters: Filters;
  refreshMs: number;
  tab: Verdict | "ALL";
  onTab: (t: Verdict | "ALL") => void;
  category: string | null;
  onClearCategory: () => void;
}) {
  const [limit, setLimit] = useState(PAGE);
  const [open, setOpen] = useState<string | null>(null);

  const key = `/api/console/events?${filterQuery(filters, { limit: String(limit) })}`;
  const { data, error, isLoading } = useSWR<ContentEvent[]>(key, fetchJson, { refreshInterval: refreshMs, keepPreviousData: true });

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-5 py-3">
        <Segmented options={TABS} value={tab} onChange={(t) => { onTab(t); setLimit(PAGE); }} />
        {category && (
          <button
            onClick={onClearCategory}
            className="inline-flex items-center gap-2 rounded-full border border-violet-400/40 bg-violet-400/10 px-3 py-1 text-xs capitalize text-violet-200 hover:bg-violet-400/20"
          >
            Reason: {category.replace("_", " ")} <span aria-hidden>✕</span>
          </button>
        )}
      </div>

      {error && !data ? (
        <div className="p-5"><ErrorNote error={error} /></div>
      ) : isLoading && !data ? (
        <div className="p-5"><Empty><Spinner className="mr-2" /> Loading…</Empty></div>
      ) : !data?.length ? (
        <div className="p-5"><Empty>Nothing here for this filter.</Empty></div>
      ) : (
        <>
          <ul className="divide-y divide-white/5">
            {data.map((e) => {
              const isOpen = open === e.content_id;
              const isVideo = e.file_type?.startsWith("video/");
              return (
                <Fragment key={e.content_id}>
                  <li>
                    <button
                      onClick={() => setOpen(isOpen ? null : e.content_id)}
                      aria-expanded={isOpen}
                      className={`grid w-full grid-cols-[auto_1fr_auto] items-center gap-4 px-5 py-3 text-left transition hover:bg-white/[0.03] sm:grid-cols-[auto_minmax(0,1.2fr)_auto_minmax(0,2fr)_auto] ${isOpen ? "bg-white/[0.03]" : ""}`}
                    >
                      <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/5 text-slate-400">
                        {isVideo ? <FilmIcon className="h-4 w-4" /> : <ImageIcon className="h-4 w-4" />}
                      </span>
                      <span className="min-w-0">
                        <span className="block truncate text-sm text-slate-200">{fileName(e.s3_key)}</span>
                        <span className="block text-xs text-slate-500">{timeAgo(e.uploaded_at)}</span>
                      </span>
                      <span className="justify-self-end sm:justify-self-start"><VerdictBadge verdict={e.verdict} /></span>
                      <span className="hidden truncate text-sm text-slate-400 sm:block">{friendlyReason(e)}</span>
                      <span className={`hidden text-slate-500 transition sm:block ${isOpen ? "rotate-180" : ""}`}>⌄</span>
                    </button>
                  </li>
                  {isOpen && (
                    <li className="bg-white/[0.02] px-5 py-4">
                      <p className="text-sm text-slate-200">{friendlyReason(e)}</p>
                      <dl className="mt-4 grid gap-x-8 gap-y-3 text-sm sm:grid-cols-4">
                        <Detail label="Reason" value={e.category === "none" ? "—" : e.category} />
                        <Detail label="Confidence" value={`${Math.round(e.confidence * 100)}%`} />
                        <Detail label="Checked by" value={SOURCE_LABEL[e.source] ?? e.source} />
                        <Detail label="Action" value={e.action} />
                        <Detail label="Uploaded" value={new Date(e.uploaded_at).toLocaleString()} />
                        <Detail label="Size" value={e.file_size != null ? `${Math.round(e.file_size / 1024)} KB` : "—"} />
                        <Detail label="Human review" value={e.review_outcome ?? "Not reviewed"} />
                        <Detail label="ID" value={e.content_id} mono />
                      </dl>
                    </li>
                  )}
                </Fragment>
              );
            })}
          </ul>
          {data.length >= limit && limit < 500 && (
            <div className="border-t border-white/5 p-3 text-center">
              <button onClick={() => setLimit((l) => Math.min(l + PAGE * 2, 500))} className="text-sm text-slate-400 hover:text-white">
                Show more
              </button>
            </div>
          )}
        </>
      )}
    </Card>
  );
}

function Detail({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className={`mt-0.5 truncate capitalize text-slate-200 ${mono ? "font-mono text-xs normal-case" : ""}`}>{value}</dd>
    </div>
  );
}
