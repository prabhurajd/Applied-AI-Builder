import Link from "next/link";
import { Sparkles } from "lucide-react";

export function Navbar() {
  return (
    <header className="sticky top-0 z-20 backdrop-blur-md bg-[color:var(--bg)]/70 border-b border-[color:var(--border)]">
      <div className="max-w-6xl mx-auto flex items-center justify-between px-6 py-4">
        <Link href="/" className="flex items-center gap-2 group">
          <div className="w-8 h-8 rounded-lg grid place-items-center" style={{ background: "var(--grad-1)" }}>
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div className="leading-tight">
            <div className="text-[15px] font-semibold tracking-tight">DDR Generator</div>
            <div className="text-[11px] text-[color:var(--fg-dim)]">Inspection + Thermal → Report</div>
          </div>
        </Link>
        <nav className="flex items-center gap-5 text-sm text-[color:var(--fg-muted)]">
          <a
            href="https://github.com"
            target="_blank"
            rel="noreferrer"
            className="hover:text-[color:var(--fg)] transition-colors"
          >
            Source
          </a>
          <Link
            href="/jobs/new"
            className="hover:text-[color:var(--fg)] transition-colors hidden sm:inline"
          >
            How it works
          </Link>
        </nav>
      </div>
    </header>
  );
}
