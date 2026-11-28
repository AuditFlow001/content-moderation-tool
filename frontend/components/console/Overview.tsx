"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { VERDICT_COLOR, VERDICTS, type Stats, type Verdict } from "@/lib/api";
import { Card, CardTitle, Empty, ErrorNote, SOURCE_LABEL, Spinner, VERDICT_ICON, VERDICT_LABEL } from "./ui";

const AXIS = { stroke: "#475569", fontSize: 11, tickLine: false, axisLine: false } as const;
const shortDay = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
const pct = (n: number, d: number) => (d ? Math.round((n / d) * 100) : 0);

export default function Overview({
  stats,
  error,
  loading,
  onCategory,
}: {
  stats?: Stats;
  error?: unknown;
  loading: boolean;
  onCategory: (c: string) => void;
}) {
  if (error && !stats) return <ErrorNote error={error} />;
  if (loading && !stats)
    return (
      <Empty>
        <Spinner className="mr-2" /> Loading…
      </Empty>
    );
  if (!stats) return null;

  const { summary } = stats;
  const counts: Record<Verdict, number> = { FLAGGED: summary.flagged, REVIEW: summary.review, SAFE: summary.safe };

  return (
    <div className="space-y-4">
      {/* KPI tiles */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Card className="p-5">
          <p className="text-sm text-slate-400">Files checked</p>
          <p className="mt-2 text-3xl font-semibold tabular-nums text-white">{summary.total.toLocaleString()}</p>
          <SplitBar counts={counts} total={summary.total} />
        </Card>
        {(["FLAGGED", "REVIEW", "SAFE"] as const).map((v) => {
          const Icon = VERDICT_ICON[v];
          return (
            <Card key={v} className="p-5">
              <p className="flex items-center gap-2 text-sm text-slate-400">
                <Icon className="h-4 w-4" style={{ color: VERDICT_COLOR[v] }} />
                {VERDICT_LABEL[v]}
              </p>
              <p className="mt-2 text-3xl font-semibold tabular-nums" style={{ color: VERDICT_COLOR[v] }}>
                {counts[v].toLocaleString()}
              </p>
              <p className="mt-2 text-xs text-slate-500">{pct(counts[v], summary.total)}% of all files</p>
            </Card>
          );
        })}
      </div>

      {summary.total === 0 ? (
        <Empty>No files checked in this period yet. Upload one above to get started.</Empty>
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="p-5 lg:col-span-2">
            <CardTitle title="Activity" sub="Files checked per day" action={<Legend />} />
            <ActivityChart daily={stats.daily} />
          </Card>

          <div className="space-y-4">
            <Card className="p-5">
              <CardTitle title="Why files were flagged" sub="Click a reason to see those files" />
              <Reasons categories={stats.categories} onCategory={onCategory} />
            </Card>
            <Card className="p-5">
              <CardTitle title="Who decided" sub="Quick scan vs. deep AI check" />
              <Sources sources={stats.sources} />
              {stats.fp_rate.length > 0 && <FalsePositives fp={stats.fp_rate} />}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}

function SplitBar({ counts, total }: { counts: Record<Verdict, number>; total: number }) {
  return (
    <div className="mt-3 flex h-1.5 overflow-hidden rounded-full bg-white/5">
      {total > 0 &&
        VERDICTS.map((v) => (
          <div key={v} style={{ width: `${(counts[v] / total) * 100}%`, backgroundColor: VERDICT_COLOR[v] }} />
        ))}
    </div>
  );
}

function Legend() {
  return (
    <div className="flex gap-3 text-xs text-slate-500">
      {VERDICTS.map((v) => (
        <span key={v} className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: VERDICT_COLOR[v] }} />
          {VERDICT_LABEL[v]}
        </span>
      ))}
    </div>
  );
}

function ActivityChart({ daily }: { daily: Stats["daily"] }) {
  const byDay = new Map<string, Record<string, number | string>>();
  for (const r of daily) {
    const row = byDay.get(r.day) ?? { day: r.day, FLAGGED: 0, REVIEW: 0, SAFE: 0 };
    row[r.verdict] = r.count;
    byDay.set(r.day, row);
  }
  const data = [...byDay.values()];

  return (
    <div className="h-64">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 5, right: 0, left: -24, bottom: 0 }} barCategoryGap="25%">
          <CartesianGrid stroke="#ffffff0d" vertical={false} />
          <XAxis dataKey="day" tickFormatter={shortDay} {...AXIS} />
          <YAxis allowDecimals={false} {...AXIS} />
          <Tooltip
            cursor={{ fill: "#ffffff08" }}
            contentStyle={{ background: "#0b0e16", border: "1px solid #ffffff1a", borderRadius: 10, fontSize: 12 }}
            labelFormatter={(d) => shortDay(String(d))}
            formatter={(value, name) => [value, VERDICT_LABEL[name as Verdict] ?? name]}
          />
          {(["SAFE", "REVIEW", "FLAGGED"] as const).map((v, i, arr) => (
            <Bar
              key={v}
              dataKey={v}
              stackId="v"
              fill={VERDICT_COLOR[v]}
              maxBarSize={36}
              radius={i === arr.length - 1 ? [4, 4, 0, 0] : 0}
              isAnimationActive={false}
            />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function Reasons({ categories, onCategory }: { categories: Stats["categories"]; onCategory: (c: string) => void }) {
  const flagged = categories.filter((c) => c.flagged_count > 0);
  if (!flagged.length) return <p className="text-sm text-slate-500">Nothing flagged in this period. 🎉</p>;
  const max = Math.max(...flagged.map((c) => c.flagged_count));
  return (
    <ul className="space-y-1">
      {flagged.map((c) => (
        <li key={c.category}>
          <button
            onClick={() => onCategory(c.category)}
            className="group w-full rounded-lg px-2 py-1.5 text-left hover:bg-white/5"
          >
            <div className="flex items-center justify-between text-sm">
              <span className="capitalize text-slate-200">{c.category.replace("_", " ")}</span>
              <span className="tabular-nums text-slate-400">{c.flagged_count}</span>
            </div>
            <div className="mt-1.5 h-1.5 rounded-full bg-white/5">
              <div
                className="h-1.5 rounded-full bg-rose-500/80 group-hover:bg-rose-400"
                style={{ width: `${(c.flagged_count / max) * 100}%` }}
              />
            </div>
          </button>
        </li>
      ))}
    </ul>
  );
}

const SOURCE_COLOR: Record<string, string> = { rekognition: "#22d3ee", gpt4o: "#a78bfa", system: "#64748b" };

function Sources({ sources }: { sources: Stats["sources"] }) {
  const total = sources.reduce((s, r) => s + r.count, 0);
  return (
    <ul className="space-y-2.5">
      {sources.map((s) => (
        <li key={s.source} className="flex items-center gap-3 text-sm">
          <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: SOURCE_COLOR[s.source] ?? "#94a3b8" }} />
          <span className="flex-1 text-slate-200">{SOURCE_LABEL[s.source] ?? s.source}</span>
          <span className="tabular-nums text-slate-400">{pct(s.count, total)}%</span>
        </li>
      ))}
    </ul>
  );
}

function FalsePositives({ fp }: { fp: Stats["fp_rate"] }) {
  const resolved = fp.reduce((s, r) => s + r.resolved, 0);
  const cleared = fp.reduce((s, r) => s + r.cleared, 0);
  return (
    <p className="mt-4 border-t border-white/5 pt-3 text-xs text-slate-500">
      Reviewers cleared <span className="text-amber-300">{pct(cleared, resolved)}%</span> of reviewed files ({cleared} of {resolved}).
    </p>
  );
}
