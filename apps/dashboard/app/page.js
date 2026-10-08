import Link from "next/link";

const WORKSPACES = [
  {
    name: "Gold",
    symbol: "XAUUSD",
    venue: "Vantage MT5 chart · GC=F research proxy",
    href: "/gold",
    accent: "border-amber-300/25 bg-amber-300/[0.045]",
    badge: "Current focus",
    description: "Review the Vantage Gold chart, separate GC=F research, the candidate setup, AI views, and practice journal.",
  },
  {
    name: "ZEC",
    symbol: "ZECUSDT",
    venue: "Binance Futures · optional Vantage MT5 chart",
    href: "/binance/zec",
    accent: "border-white/10 bg-[var(--bg-card)]",
    badge: "Separate workspace",
    description: "A separate crypto futures page with its own data, strategy hypothesis, and paper journal.",
  },
];

const STEPS = [
  ["01", "Read the market", "Check price, chart, source, and timestamp."],
  ["02", "Review the setup", "Compare the rules with the AI's Bull and Bear cases."],
  ["03", "Record practice", "Log a paper trade manually; nothing is sent to a broker."],
];

export default function HomePage() {
  return (
    <main className="mx-auto max-w-7xl space-y-8 py-3 sm:py-5">
      <header className="grid gap-6 xl:grid-cols-[1.3fr_0.7fr] xl:items-end">
        <div className="max-w-3xl">
          <p className="font-mono text-xs font-semibold uppercase tracking-[0.18em] text-amber-300">Your trading research workspace</p>
          <h1 className="mt-3 text-3xl font-bold leading-tight text-white sm:text-4xl lg:text-5xl">Understand the setup before you practice it.</h1>
          <p className="mt-4 max-w-2xl text-base leading-7 text-white/60">Separate Gold and ZEC workspaces for charting, strategy research, and practice journals, with a dedicated desk for optional MT5 demo agents.</p>
        </div>
        <div className="flex items-start gap-3 rounded-2xl border border-amber-300/15 bg-amber-300/[0.04] p-4 sm:p-5">
          <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-amber-300/10 text-amber-200">i</span>
          <div><p className="text-sm font-semibold text-white">Research and demo mode</p><p className="mt-1 text-sm leading-5 text-white/55">Gold charts use Vantage XAUUSD; its scanner remains GC=F research. Optional MT5 agents are demo-only and start paused. Check feed and EA status before relying on them.</p></div>
        </div>
      </header>

      <section aria-label="How to use this workspace" className="grid gap-3 md:grid-cols-3">
        {STEPS.map(([number, title, detail]) => <article key={number} className="flex gap-4 rounded-xl border border-white/[0.08] bg-white/[0.02] p-4 sm:p-5"><span className="font-mono text-sm font-semibold text-amber-300">{number}</span><div><h2 className="text-sm font-semibold text-white">{title}</h2><p className="mt-1 text-sm leading-5 text-white/50">{detail}</p></div></article>)}
      </section>

      <section aria-labelledby="workspaces-title" className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="font-mono text-[10px] uppercase tracking-[0.18em] text-white/40">Choose an instrument</p><h2 id="workspaces-title" className="mt-1 text-xl font-semibold text-white">Market workspaces</h2></div><Link href="/analytics" className="text-sm text-white/55 underline decoration-white/20 underline-offset-4 hover:text-white">Open journal results →</Link></div>
        <div className="grid items-stretch gap-4 lg:grid-cols-2">
          {WORKSPACES.map((workspace) => <Link key={workspace.href} href={workspace.href} className={`group flex min-h-64 flex-col justify-between rounded-2xl border p-5 transition hover:-translate-y-0.5 hover:border-amber-300/35 sm:p-7 ${workspace.accent}`}>
            <div className="flex items-start justify-between gap-4"><div><span className="inline-flex rounded-full border border-white/10 bg-black/10 px-2.5 py-1 text-[10px] font-mono uppercase tracking-wide text-white/60">{workspace.badge}</span><p className="mt-5 font-mono text-sm font-semibold tracking-wide text-amber-200">{workspace.symbol}</p><h3 className="mt-1 text-3xl font-bold text-white sm:text-4xl">{workspace.name}</h3></div><span className="flex h-11 w-11 items-center justify-center rounded-full border border-white/15 text-lg text-white/60 transition group-hover:border-amber-300/30 group-hover:text-amber-200">↗</span></div>
            <div><p className="text-sm text-white/65">{workspace.venue}</p><p className="mt-2 max-w-xl text-sm leading-6 text-white/45">{workspace.description}</p><span className="mt-5 inline-flex min-h-11 items-center rounded-lg bg-white/[0.08] px-4 text-sm font-semibold text-white transition group-hover:bg-amber-300 group-hover:text-[#111923]">Open {workspace.name} workspace</span></div>
          </Link>)}
        </div>
      </section>

      <nav aria-label="More research" className="flex flex-wrap gap-3 border-t border-white/[0.08] pt-5"><Link href="/research" className="rounded-lg border border-white/10 px-4 py-3 text-sm text-white/60 transition hover:bg-white/[0.04] hover:text-white">Strategy research and backtests</Link><Link href="/analytics" className="rounded-lg border border-white/10 px-4 py-3 text-sm text-white/60 transition hover:bg-white/[0.04] hover:text-white">Paper journal analytics</Link></nav>
    </main>
  );
}
