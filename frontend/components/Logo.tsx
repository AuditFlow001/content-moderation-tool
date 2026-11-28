export default function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold tracking-tight ${className}`}>
      <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden>
        <path
          d="M12 2.5 4 5.5v6.2c0 4.6 3.3 8.7 8 9.8 4.7-1.1 8-5.2 8-9.8V5.5l-8-3Z"
          fill="url(#af-shield)"
        />
        <path d="m8.5 12 2.4 2.4 4.6-4.8" stroke="#07090f" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <defs>
          <linearGradient id="af-shield" x1="4" y1="2" x2="20" y2="22">
            <stop stopColor="#a78bfa" />
            <stop offset="1" stopColor="#22d3ee" />
          </linearGradient>
        </defs>
      </svg>
      AuditFlow
    </span>
  );
}
