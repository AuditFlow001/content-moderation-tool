import type { ReactNode } from "react";
import Logo from "./Logo";
import {
  AlertIcon,
  ArchiveIcon,
  ArrowRight,
  BanIcon,
  BoltIcon,
  ChartIcon,
  CheckIcon,
  ClockIcon,
  EyeIcon,
  FileTextIcon,
  FilmIcon,
  ImageIcon,
  UploadIcon,
} from "./icons";

const OUTCOMES = [
  { icon: CheckIcon, label: "Safe", line: "Looks fine. It stays up.", color: "#10b981" },
  { icon: AlertIcon, label: "Needs review", line: "Borderline. A person checks it.", color: "#f59e0b" },
  { icon: BanIcon, label: "Flagged", line: "Breaks the rules. It comes down.", color: "#f43f5e" },
];

const WATCHES_FOR = ["Nudity", "Violence", "Hate symbols", "Drugs", "Other harmful content"];

export default function Landing({ onStart }: { onStart: () => void }) {
  return (
    <div className="relative flex-1 overflow-hidden">
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="absolute -top-40 left-1/2 h-[560px] w-[900px] -translate-x-1/2 rounded-full bg-violet-600/20 blur-[120px]" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#ffffff08_1px,transparent_1px),linear-gradient(to_bottom,#ffffff08_1px,transparent_1px)] bg-[size:56px_56px] [mask-image:radial-gradient(ellipse_at_top,black_25%,transparent_70%)]" />
      </div>

      <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <Logo className="text-lg text-white" />
        <nav className="flex items-center gap-6 text-sm text-slate-400">
          <a href="#about" className="hidden hover:text-white sm:inline">How it works</a>
          <a href="#outcomes" className="hidden hover:text-white sm:inline">Outcomes</a>
          <button onClick={onStart} className="rounded-full border border-white/15 px-4 py-1.5 text-white transition hover:bg-white/10">
            Open app
          </button>
        </nav>
      </header>

      {/* ── Hero ─────────────────────────────────────────────────────────── */}
      <section className="relative z-10 mx-auto max-w-6xl px-6 pt-16 pb-24 text-center sm:pt-24">
        <h1 className="mx-auto max-w-4xl text-5xl font-semibold tracking-tight text-white sm:text-7xl">
          Moderate every upload.{" "}
          <span className="bg-gradient-to-r from-violet-400 to-cyan-300 bg-clip-text text-transparent">Audit every decision.</span>
        </h1>
        <p className="mx-auto mt-6 max-w-2xl text-lg text-slate-400">
          AuditFlow scans images and videos with AWS Rekognition, escalates the hard calls to GPT-4o Vision, and keeps an
          audit trail your compliance team can rely on.
        </p>
        <button
          onClick={onStart}
          className="group mt-10 inline-flex items-center gap-2 rounded-full bg-white px-7 py-3 font-medium text-slate-950 shadow-[0_0_40px_-8px] shadow-violet-400 transition hover:bg-slate-200"
        >
          Start checking content
          <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
        </button>

        <HeroVisual />
      </section>

      {/* ── How it works (About) ─────────────────────────────────────────── */}
      <section id="about" className="relative z-10 border-t border-white/5 bg-white/[0.015]">
        <div className="mx-auto max-w-6xl px-6 py-24">
          <SectionTitle kicker="About" title="How it works" sub="Four steps, fully automatic." />
          <FlowDiagram />
        </div>
      </section>

      {/* ── Outcomes ─────────────────────────────────────────────────────── */}
      <section id="outcomes" className="relative z-10 mx-auto max-w-6xl px-6 py-24">
        <SectionTitle kicker="Outcomes" title="Every upload gets one of three results" />
        <div className="mt-12 grid gap-4 sm:grid-cols-3">
          {OUTCOMES.map(({ icon: Icon, label, line, color }) => (
            <div key={label} className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 text-center">
              <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl" style={{ backgroundColor: `${color}1a`, color }}>
                <Icon className="h-7 w-7" />
              </span>
              <h3 className="mt-4 text-lg font-medium text-white">{label}</h3>
              <p className="mt-1 text-sm text-slate-400">{line}</p>
            </div>
          ))}
        </div>
        <div className="mt-8 flex flex-wrap items-center justify-center gap-2 text-sm">
          <span className="text-slate-500">It watches for</span>
          {WATCHES_FOR.map((w) => (
            <span key={w} className="rounded-full border border-white/10 px-3 py-1 text-slate-300">{w}</span>
          ))}
        </div>
      </section>

      {/* ── Smart + audit-ready ─────────────────────────────────────────── */}
      <section className="relative z-10 border-t border-white/5 bg-white/[0.015]">
        <div className="mx-auto grid max-w-6xl gap-6 px-6 py-24 lg:grid-cols-2">
          <CostCard />
          <AuditCard />
        </div>
      </section>

      {/* ── CTA ─────────────────────────────────────────────────────────── */}
      <section className="relative z-10 mx-auto max-w-6xl px-6 py-24 text-center">
        <h2 className="text-3xl font-semibold tracking-tight text-white">Try it with your own file</h2>
        <p className="mt-2 text-slate-400">See the result in seconds.</p>
        <button onClick={onStart} className="mt-8 inline-flex items-center gap-2 rounded-full bg-white px-7 py-3 font-medium text-slate-950 hover:bg-slate-200">
          Start checking content <ArrowRight className="h-4 w-4" />
        </button>
      </section>

      <footer className="relative z-10 border-t border-white/5 py-8 text-center text-xs text-slate-500">AuditFlow · auditflowlens</footer>
    </div>
  );
}

function SectionTitle({ kicker, title, sub }: { kicker: string; title: string; sub?: string }) {
  return (
    <div className="text-center">
      <p className="text-xs font-medium uppercase tracking-[0.2em] text-violet-300">{kicker}</p>
      <h2 className="mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">{title}</h2>
      {sub && <p className="mt-2 text-slate-400">{sub}</p>}
    </div>
  );
}

/* A mock "file → result" card that shows what the product does at a glance. */
function HeroVisual() {
  const rows = [
    { icon: ImageIcon, name: "beach-day.jpg", verdict: "Safe", color: "#10b981" },
    { icon: FilmIcon, name: "street-fight.mp4", verdict: "Flagged", color: "#f43f5e", note: "Violence" },
    { icon: ImageIcon, name: "party-night.png", verdict: "Needs review", color: "#f59e0b" },
  ];
  return (
    <div className="mx-auto mt-16 max-w-xl rounded-2xl border border-white/10 bg-[#0d111b]/90 p-2 text-left shadow-2xl shadow-violet-950/40">
      {rows.map(({ icon: Icon, name, verdict, color, note }, i) => (
        <div key={name} className={`flex items-center gap-3 rounded-xl px-4 py-3 ${i % 2 ? "bg-white/[0.02]" : ""}`}>
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/5 text-slate-400"><Icon className="h-5 w-5" /></span>
          <span className="flex-1 truncate text-sm text-slate-200">{name}</span>
          {note && <span className="hidden text-xs text-slate-500 sm:inline">{note}</span>}
          <span className="rounded-full px-2.5 py-0.5 text-xs font-medium" style={{ color, backgroundColor: `${color}1f` }}>{verdict}</span>
        </div>
      ))}
    </div>
  );
}

function Node({ icon, title, line, accent }: { icon: ReactNode; title: string; line: string; accent: string }) {
  return (
    <div className="relative flex flex-col items-center text-center">
      <span className="flex h-16 w-16 items-center justify-center rounded-2xl border border-white/10 bg-[#0d111b]" style={{ color: accent, boxShadow: `0 0 32px -10px ${accent}` }}>
        {icon}
      </span>
      <h3 className="mt-4 font-medium text-white">{title}</h3>
      <p className="mt-1 max-w-[12rem] text-sm text-slate-400">{line}</p>
    </div>
  );
}

function Arrow() {
  return (
    <div aria-hidden className="flex items-center justify-center py-2 text-slate-600 md:pt-6 md:py-0">
      <ArrowRight className="h-5 w-5 rotate-90 md:rotate-0" />
    </div>
  );
}

/* Upload → Quick scan → Decision → Record, with the "not sure?" detour drawn under it. */
function FlowDiagram() {
  return (
    <div className="mt-14">
      <div className="grid grid-cols-1 items-start md:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr]">
        <Node icon={<UploadIcon className="h-7 w-7" />} title="1. You upload" line="A photo or video" accent="#a78bfa" />
        <Arrow />
        <Node icon={<BoltIcon className="h-7 w-7" />} title="2. Quick AI scan" line="Done in seconds" accent="#22d3ee" />
        <Arrow />
        <Node icon={<CheckIcon className="h-7 w-7" />} title="3. Decision" line="Safe, review or flagged" accent="#10b981" />
        <Arrow />
        <Node icon={<ArchiveIcon className="h-7 w-7" />} title="4. Kept on record" line="Ready for audits" accent="#f59e0b" />
      </div>

      {/* Detour: only when the quick scan isn't sure */}
      <div className="relative mx-auto mt-10 max-w-md md:mt-16">
        <svg aria-hidden viewBox="0 0 448 60" preserveAspectRatio="none" className="absolute -top-14 left-0 hidden h-14 w-full md:block" fill="none">
          <path d="M40 2 C40 40, 70 56, 110 56" stroke="#64748b" strokeDasharray="4 4" strokeWidth="1.5" />
          <path d="M338 56 C378 56, 408 40, 408 6" stroke="#64748b" strokeDasharray="4 4" strokeWidth="1.5" markerEnd="url(#af-arrow)" />
          <defs>
            <marker id="af-arrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M0 0 10 5 0 10z" fill="#64748b" />
            </marker>
          </defs>
        </svg>
        <div className="flex items-center gap-4 rounded-2xl border border-dashed border-violet-400/40 bg-violet-500/5 px-5 py-4">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-violet-500/15 text-violet-300">
            <EyeIcon className="h-6 w-6" />
          </span>
          <div className="text-left">
            <p className="font-medium text-white">Not sure? A smarter AI takes a closer look.</p>
            <p className="text-sm text-slate-400">Only the tricky cases go here.</p>
          </div>
        </div>
      </div>
    </div>
  );
}

/* Visual: every upload gets the cheap scan; only a few need the expensive one. */
function CostCard() {
  return (
    <div className="rounded-2xl border border-white/10 bg-[#0d111b] p-8">
      <p className="text-xs font-medium uppercase tracking-[0.2em] text-cyan-300">Smart on cost</p>
      <h3 className="mt-3 text-2xl font-semibold text-white">Fast check first. Deep check only if needed.</h3>
      <div className="mt-8 space-y-6">
        <Bar label="Quick scan" tag="every upload" price="$" width="100%" color="#22d3ee" icon={<BoltIcon className="h-4 w-4" />} />
        <Bar label="Deep AI check" tag="only unsure ones" price="$$$" width="22%" color="#a78bfa" icon={<EyeIcon className="h-4 w-4" />} />
      </div>
    </div>
  );
}

function Bar({ label, tag, price, width, color, icon }: { label: string; tag: string; price: string; width: string; color: string; icon: ReactNode }) {
  return (
    <div>
      <div className="mb-2 flex items-center justify-between text-sm">
        <span className="inline-flex items-center gap-2 text-slate-200"><span style={{ color }}>{icon}</span>{label}<span className="text-slate-500">· {tag}</span></span>
        <span className="font-mono text-xs" style={{ color }}>{price}</span>
      </div>
      <div className="h-3 rounded-full bg-white/5">
        <div className="h-3 rounded-full" style={{ width, background: `linear-gradient(90deg, ${color}55, ${color})` }} />
      </div>
    </div>
  );
}

/* Visual: a miniature compliance report. */
function AuditCard() {
  const bars = [40, 65, 30, 80, 55, 70, 45];
  return (
    <div className="rounded-2xl border border-white/10 bg-[#0d111b] p-8">
      <p className="text-xs font-medium uppercase tracking-[0.2em] text-amber-300">Audit-ready</p>
      <h3 className="mt-3 text-2xl font-semibold text-white">Every decision, on record.</h3>
      <div className="mt-8 flex gap-6">
        <div aria-hidden className="w-36 shrink-0 rotate-[-3deg] rounded-lg bg-slate-100 p-3 shadow-xl">
          <div className="h-1.5 w-16 rounded bg-slate-800" />
          <div className="mt-1 h-1 w-10 rounded bg-slate-400" />
          <div className="mt-3 flex h-14 items-end gap-1">
            {bars.map((h, i) => (
              <div key={i} className="flex-1 rounded-sm bg-violet-500" style={{ height: `${h}%` }} />
            ))}
          </div>
          <div className="mt-3 space-y-1">
            <div className="h-1 rounded bg-slate-300" />
            <div className="h-1 w-4/5 rounded bg-slate-300" />
            <div className="h-1 w-3/5 rounded bg-slate-300" />
          </div>
        </div>
        <ul className="space-y-4 text-sm">
          {[
            { icon: ChartIcon, text: "Live dashboard" },
            { icon: FileTextIcon, text: "Weekly & monthly PDF reports" },
            { icon: ClockIcon, text: "Full history with reasons" },
          ].map(({ icon: Icon, text }) => (
            <li key={text} className="flex items-center gap-3 text-slate-300">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/5 text-amber-300"><Icon className="h-4 w-4" /></span>
              {text}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
