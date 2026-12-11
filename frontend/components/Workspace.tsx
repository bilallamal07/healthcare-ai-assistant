"use client";

import { useState } from "react";
import DocumentsTab from "./DocumentsTab";
import ChatTab from "./ChatTab";
import ReportTab from "./ReportTab";
import ExercisesTab from "./ExercisesTab";

const TABS = ["Chat", "Docs", "Exercises", "Report"] as const;
type Tab = (typeof TABS)[number];

export default function Workspace({ caseId }: { caseId: string | null }) {
  const [active, setActive] = useState<Tab>("Docs");

  return (
    <main className="flex min-w-0 flex-1 flex-col">
      {/* Tab bar */}
      <div className="glass flex gap-1 border-b border-line px-3 pt-2">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setActive(t)}
            className={`relative rounded-t-lg px-3.5 py-2 text-sm transition ${
              active === t
                ? "font-semibold text-medical after:absolute after:inset-x-2 after:-bottom-px after:h-0.5 after:rounded-full after:bg-medical"
                : "text-body hover:text-heading hover:bg-card-2"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {!caseId ? (
        <EmptyState>
          No case selected. Use{" "}
          <span className="font-medium text-heading">+ New Case</span> to begin
          patient intake.
        </EmptyState>
      ) : active === "Docs" ? (
        <DocumentsTab caseId={caseId} />
      ) : active === "Chat" ? (
        <ChatTab caseId={caseId} />
      ) : active === "Exercises" ? (
        <ExercisesTab caseId={caseId} />
      ) : (
        <ReportTab caseId={caseId} />
      )}
    </main>
  );
}

function EmptyState({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-1 items-center justify-center p-8 text-center">
      <p className="max-w-sm text-sm text-body">{children}</p>
    </div>
  );
}
