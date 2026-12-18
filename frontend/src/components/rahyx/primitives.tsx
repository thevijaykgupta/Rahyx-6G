import { cn } from "@/lib/utils";
import type { ReactNode } from "react";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  demo,
}: {
  eyebrow: string;
  title: string;
  description?: string;
  actions?: ReactNode;
  /** Set when the page shows illustrative values that are not backend measurements. */
  demo?: string;
}) {
  return (
    <div className="flex items-end justify-between gap-6 border-b border-border px-6 py-4">
      <div className="min-w-0">
        <div className="data text-[10px] uppercase tracking-[0.18em] text-foreground-subtle">
          {eyebrow}
        </div>
        <h1 className="mt-1 text-[18px] font-semibold tracking-tight">{title}</h1>
        {description && (
          <p className="mt-0.5 text-[12px] text-foreground-muted">{description}</p>
        )}
        {demo && (
          <div className="mt-1.5" role="note">
            <StatusPill tone="warning">Demonstration data · not measured — {demo}</StatusPill>
          </div>
        )}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Panel({
  title,
  subtitle,
  actions,
  children,
  className,
  padded = true,
}: {
  title?: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  padded?: boolean;
}) {
  return (
    <section className={cn("panel flex min-h-0 flex-col", className)}>
      {(title || actions) && (
        <header className="flex items-center justify-between border-b border-border px-3.5 py-2">
          <div className="min-w-0">
            {title && (
              <h2 className="data text-[10px] uppercase tracking-[0.18em] text-foreground-muted">
                {title}
              </h2>
            )}
            {subtitle && (
              <div className="mt-0.5 text-[12px] text-foreground-muted">{subtitle}</div>
            )}
          </div>
          {actions && <div className="flex items-center gap-1.5">{actions}</div>}
        </header>
      )}
      <div className={cn("min-h-0 flex-1", padded && "p-4")}>{children}</div>
    </section>
  );
}

export function StatusPill({
  tone = "muted",
  children,
}: {
  tone?: "success" | "warning" | "danger" | "primary" | "muted";
  children: ReactNode;
}) {
  const map = {
    success: "text-success bg-success/10 border-success/30",
    warning: "text-warning bg-warning/10 border-warning/30",
    danger: "text-danger bg-danger/10 border-danger/30",
    primary: "text-primary bg-primary/10 border-primary/30",
    muted: "text-foreground-muted bg-surface-elevated border-border",
  };
  return (
    <span
      className={cn(
        "data inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] uppercase tracking-wider",
        map[tone],
      )}
    >
      <span className="h-1 w-1 rounded-full bg-current" />
      {children}
    </span>
  );
}

export function Metric({
  label,
  value,
  unit,
  delta,
  tone = "primary",
}: {
  label: string;
  value: string | number;
  unit?: string;
  delta?: string;
  tone?: "primary" | "success" | "warning" | "danger";
}) {
  const toneText = {
    primary: "text-primary",
    success: "text-success",
    warning: "text-warning",
    danger: "text-danger",
  }[tone];
  return (
    <div className="flex flex-col">
      <div className="data text-[10px] uppercase tracking-[0.16em] text-foreground-subtle">
        {label}
      </div>
      <div className="mt-1.5 flex items-baseline gap-1.5">
        <span className={cn("data text-[28px] font-semibold leading-none", toneText)}>{value}</span>
        {unit && <span className="data text-[11px] text-foreground-muted">{unit}</span>}
      </div>
      {delta && <div className="data mt-1 text-[10px] text-foreground-muted">{delta}</div>}
    </div>
  );
}

export function Gauge({
  value,
  label,
  tone,
}: {
  value: number; // 0-100
  label?: string;
  tone?: "success" | "warning" | "danger" | "primary";
}) {
  const t =
    tone ??
    (value >= 70 ? "success" : value >= 40 ? "warning" : value > 0 ? "danger" : "primary");
  const color = {
    success: "bg-success",
    warning: "bg-warning",
    danger: "bg-danger",
    primary: "bg-primary",
  }[t];
  return (
    <div className="flex flex-col gap-1">
      {label && (
        <div className="flex items-center justify-between text-[11px] text-foreground-muted">
          <span>{label}</span>
          <span className="data text-foreground">{value.toFixed(0)}%</span>
        </div>
      )}
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-elevated">
        <div
          className={cn("h-full rounded-full transition-all", color)}
          style={{ width: `${Math.max(0, Math.min(100, value))}%` }}
        />
      </div>
    </div>
  );
}

export function Sparkline({
  values,
  tone = "primary",
  height = 28,
}: {
  values: number[];
  tone?: "primary" | "success" | "warning" | "danger";
  height?: number;
}) {
  const max = Math.max(...values);
  const min = Math.min(...values);
  const range = max - min || 1;
  const w = 100;
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = height - ((v - min) / range) * (height - 4) - 2;
      return `${x},${y}`;
    })
    .join(" ");
  const stroke = {
    primary: "stroke-primary",
    success: "stroke-success",
    warning: "stroke-warning",
    danger: "stroke-danger",
  }[tone];
  return (
    <svg viewBox={`0 0 ${w} ${height}`} className="w-full" preserveAspectRatio="none">
      <polyline points={pts} fill="none" className={stroke} strokeWidth={1.25} />
    </svg>
  );
}

export function EmptyDrop({
  title,
  hint,
  accept,
  onDrop,
}: {
  title: string;
  hint: string;
  accept?: string;
  onDrop?: (file: File) => void;
}) {
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && onDrop) {
      onDrop(file);
    }
  };

  return (
    <label className="flex h-full min-h-[260px] cursor-pointer flex-col items-center justify-center rounded-md border border-dashed border-border bg-background/40 px-4 py-10 text-center transition-colors hover:border-primary/50 hover:bg-surface">
      <div className="data text-[10px] uppercase tracking-[0.2em] text-foreground-subtle">
        Empty state · awaiting input
      </div>
      <div className="mt-2 text-[14px] font-medium text-foreground">{title}</div>
      <div className="mt-1 max-w-sm text-[12px] text-foreground-muted">{hint}</div>
      <input type="file" className="hidden" accept={accept} onChange={handleFileChange} />
      <span className="mt-4 rounded-md border border-border bg-surface px-3 py-1.5 text-[12px] text-foreground hover:bg-surface-elevated">
        Browse files
      </span>
    </label>
  );
}
