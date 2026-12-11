"use client";

import type { Confidence, Finding } from "@/lib/types";

const CONF_STYLES: Record<Confidence, string> = {
  high: "bg-success/10 text-success",
  medium: "bg-warn/10 text-warn",
  low: "bg-card-2 text-muted",
};

export default function FindingCard({ finding }: { finding: Finding }) {
  return (
    <div
      className={`animate-rise rounded-xl border p-3.5 transition ${
        finding.is_critical
          ? "border-critical/40 bg-critical/10"
          : "border-line bg-card/60 hover:bg-card"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <p
          className={`text-sm font-semibold ${
            finding.is_critical ? "text-heading" : "text-medical"
          }`}
        >
          {finding.is_critical && (
            <span className="mr-1 rounded bg-critical-fill px-1.5 py-0.5 text-xs font-bold text-on-accent">
              CRITICAL
            </span>
          )}
          {finding.title}
        </p>
        <span
          className={`shrink-0 rounded px-2 py-0.5 text-xs font-medium capitalize ${CONF_STYLES[finding.confidence]}`}
        >
          {finding.confidence}
        </span>
      </div>
      {finding.detail && (
        <p className="mt-1 text-sm text-body">{finding.detail}</p>
      )}
    </div>
  );
}
