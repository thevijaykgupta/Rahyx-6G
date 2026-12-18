import { Link, useRouterState } from "@tanstack/react-router";
import { useEffect, useState, type ReactNode } from "react";
import {
  LayoutDashboard,
  Network,
  Radio,
  LineChart,
  Bell,
  Command,
  ChevronsLeft,
  ChevronsRight,
  Dot,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/wireless", label: "Wireless PHY", icon: Radio },
  { to: "/routing", label: "Network Simulator", icon: Network },
  { to: "/research", label: "Research Results", icon: LineChart },
  { to: "/uadco", label: "UADCO-6G (Phase 2)", icon: Network },
] as const;

function useSessionClock() {
  const [t, setT] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const id = setInterval(() => setT(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => clearInterval(id);
  }, []);
  const h = String(Math.floor(t / 3600)).padStart(2, "0");
  const m = String(Math.floor((t % 3600) / 60)).padStart(2, "0");
  const s = String(t % 60).padStart(2, "0");
  return `${h}:${m}:${s}`;
}

export function AppShell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const path = useRouterState({ select: (s) => s.location.pathname });
  const clock = useSessionClock();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
      if (e.key === "Escape") setPaletteOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="flex h-screen w-full overflow-hidden bg-background text-foreground">
      {/* Left rail */}
      <aside
        className={cn(
          "flex h-full flex-col border-r border-border bg-surface transition-[width] duration-150",
          collapsed ? "w-14" : "w-60",
        )}
      >
        <div className="flex h-12 items-center gap-2 border-b border-border px-3">
          <div className="flex h-6 w-6 items-center justify-center rounded-sm bg-primary/15 text-primary">
            <span className="data text-[11px] font-semibold">RX</span>
          </div>
          {!collapsed && (
            <div className="flex min-w-0 flex-col leading-tight">
              <span className="text-[13px] font-semibold tracking-tight">RAHYX-6G</span>
              <span className="data text-[10px] text-foreground-subtle">6G-inspired simulation</span>
            </div>
          )}
        </div>

        <nav className="flex-1 overflow-y-auto py-2">
          {NAV.map(({ to, label, icon: Icon }) => {
            const active = to === "/" ? path === "/" : path.startsWith(to);
            return (
              <Link
                key={to}
                to={to}
                className={cn(
                  "group mx-2 my-0.5 flex items-center gap-2.5 rounded-md px-2 py-1.5 text-[13px] transition-colors",
                  active
                    ? "bg-primary/10 text-foreground"
                    : "text-foreground-muted hover:bg-surface-elevated hover:text-foreground",
                )}
              >
                <Icon
                  className={cn(
                    "h-4 w-4 shrink-0",
                    active ? "text-primary" : "text-foreground-muted",
                  )}
                  strokeWidth={1.5}
                />
                {!collapsed && <span className="truncate">{label}</span>}
                {active && !collapsed && (
                  <span className="ml-auto h-1 w-1 rounded-full bg-primary" />
                )}
              </Link>
            );
          })}
        </nav>

        <button
          onClick={() => setCollapsed((v) => !v)}
          className="flex h-9 items-center justify-center border-t border-border text-foreground-muted hover:text-foreground"
          aria-label="Toggle sidebar"
        >
          {collapsed ? <ChevronsRight className="h-4 w-4" /> : <ChevronsLeft className="h-4 w-4" />}
        </button>
      </aside>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="flex h-12 items-center gap-3 border-b border-border bg-surface px-4">
          <div className="flex items-center gap-2">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-success opacity-60" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-success" />
            </span>
            <span className="data text-[11px] text-foreground-muted">
              SOFTWARE SIMULATION · NOT STANDARDS-COMPLIANT
            </span>
          </div>

          <div className="ml-auto flex items-center gap-2">
            <button
              onClick={() => setPaletteOpen(true)}
              className="data hidden items-center gap-2 rounded-md border border-border bg-background px-2 py-1 text-[11px] text-foreground-muted hover:text-foreground md:flex"
            >
              <Command className="h-3 w-3" />
              <span>Jump to…</span>
              <kbd className="ml-2 rounded border border-border bg-surface-elevated px-1 text-[10px]">
                ⌘K
              </kbd>
            </button>
            <div className="data hidden items-center gap-1 rounded-md border border-border px-2 py-1 text-[11px] text-foreground-muted sm:flex">
              <Dot className="h-3 w-3 text-primary" />
              <span>SESSION</span>
              <span className="text-foreground">{clock}</span>
            </div>
            <button
              className="relative rounded-md border border-border p-1.5 text-foreground-muted hover:text-foreground"
              aria-label="Notifications"
            >
              <Bell className="h-4 w-4" />
              <span className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-warning" />
            </button>
            <div className="flex h-7 w-7 items-center justify-center rounded-full border border-border bg-surface-elevated text-[11px]">
              R
            </div>
          </div>
        </header>

        <main className="min-h-0 flex-1 overflow-auto">{children}</main>
      </div>

      {paletteOpen && <CommandPalette onClose={() => setPaletteOpen(false)} />}
    </div>
  );
}

function CommandPalette({ onClose }: { onClose: () => void }) {
  const [q, setQ] = useState("");
  const results = NAV.filter((n) => n.label.toLowerCase().includes(q.toLowerCase()));
  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm pt-[12vh]"
      onClick={onClose}
    >
      <div
        className="panel-elevated w-[560px] max-w-[92vw] overflow-hidden shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2 border-b border-border px-3 py-2">
          <Command className="h-4 w-4 text-foreground-muted" />
          <input
            autoFocus
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Jump to module, run action…"
            className="w-full bg-transparent text-[13px] outline-none placeholder:text-foreground-subtle"
          />
          <kbd className="data rounded border border-border px-1 text-[10px] text-foreground-muted">
            ESC
          </kbd>
        </div>
        <div className="max-h-80 overflow-y-auto py-1">
          {results.map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              onClick={onClose}
              className="flex items-center gap-2 px-3 py-2 text-[13px] text-foreground-muted hover:bg-surface hover:text-foreground"
            >
              <Icon className="h-4 w-4" strokeWidth={1.5} />
              <span>{label}</span>
              <span className="data ml-auto text-[10px] text-foreground-subtle">{to}</span>
            </Link>
          ))}
          {results.length === 0 && (
            <div className="px-3 py-6 text-center text-[12px] text-foreground-subtle">
              No matches
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
