"use client";

import { useCallback, useMemo, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { fetchJson, filterQuery, isoDate, VERDICTS, type ContentEvent, type Filters, type Stats, type Verdict } from "@/lib/api";
import Logo from "../Logo";
import UploadPanel from "./UploadPanel";
import ReportMenu from "./ReportMenu";
import Overview from "./Overview";
import EventLog from "./EventLog";
import { RefreshIcon } from "../icons";
import { Segmented } from "./ui";

const REFRESH_MS = 30_000;
const PERIODS = [
  { value: 7, label: "7 days" },
  { value: 30, label: "30 days" },
  { value: 90, label: "90 days" },
] as const;
type Days = (typeof PERIODS)[number]["value"];

function rangeFor(days: number) {
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - (days - 1));
  return { start: isoDate(start), end: isoDate(end) };
}

export default function Console({ onHome }: { onHome: () => void }) {
  const [days, setDays] = useState<Days>(30);
  const [tab, setTab] = useState<Verdict | "ALL">("ALL");
  const [category, setCategory] = useState<string | null>(null);
  const { mutate } = useSWRConfig();

  const range = useMemo(() => rangeFor(days), [days]);
  const statsFilters: Filters = { ...range, verdicts: [...VERDICTS], categories: [] };
  const logFilters: Filters = {
    ...range,
    verdicts: tab === "ALL" ? [...VERDICTS] : [tab],
    categories: category ? [category] : [],
  };

  const stats = useSWR<Stats>(`/api/console/stats?${filterQuery(statsFilters)}`, fetchJson, {
    refreshInterval: REFRESH_MS,
    keepPreviousData: true,
  });
  const latest = useSWR<ContentEvent[]>("/api/console/events?limit=1&start=2000-01-01", fetchJson, {
    refreshInterval: REFRESH_MS,
  });

  const refreshAll = useCallback(
    () => mutate((key) => typeof key === "string" && key.startsWith("/api/console/")),
    [mutate],
  );

  const showCategory = (c: string) => {
    setCategory(c);
    setTab("FLAGGED");
    document.getElementById("log")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="flex-1">
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#07090f]/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
          <button onClick={onHome} aria-label="Back to home" className="text-white">
            <Logo />
          </button>
          <div className="flex items-center gap-2">
            <button
              onClick={refreshAll}
              title="Refresh data"
              className="rounded-lg p-2 text-slate-400 hover:bg-white/10 hover:text-white"
            >
              <RefreshIcon className={`h-4 w-4 ${stats.isValidating ? "animate-spin" : ""}`} />
            </button>
            <ReportMenu />
            <button onClick={onHome} className="rounded-lg px-3 py-1.5 text-sm text-slate-400 hover:bg-white/10 hover:text-white">
              Home
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-14 px-6 py-10">
        {/* 1. Primary action */}
        <section>
          <SectionHead title="Check content" sub="Upload a photo or video to get a moderation decision." />
          <UploadPanel latest={latest.data?.[0]} onProcessed={refreshAll} />
        </section>

        {/* 2. Overview */}
        <section>
          <SectionHead
            title="Overview"
            sub={`Last ${days} days`}
            action={<Segmented options={PERIODS} value={days} onChange={setDays} />}
          />
          <Overview stats={stats.data} error={stats.error} loading={stats.isLoading} onCategory={showCategory} />
        </section>

        {/* 3. History */}
        <section id="log" className="scroll-mt-20">
          <SectionHead title="Content log" sub={`Every decision from the last ${days} days`} />
          <EventLog
            filters={logFilters}
            refreshMs={REFRESH_MS}
            tab={tab}
            onTab={setTab}
            category={category}
            onClearCategory={() => setCategory(null)}
          />
        </section>
      </main>
    </div>
  );
}

function SectionHead({ title, sub, action }: { title: string; sub?: string; action?: React.ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 className="text-lg font-semibold text-white">{title}</h2>
        {sub && <p className="text-sm text-slate-500">{sub}</p>}
      </div>
      {action}
    </div>
  );
}
