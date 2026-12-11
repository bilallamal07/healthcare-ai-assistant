"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { exercisePlanMarkdown } from "@/lib/exercisePlanText";
import { Markdown } from "@/lib/markdown";

function filenameBase(caseId: string) {
  return `medassist-report-${caseId.slice(0, 8)}`;
}

function downloadMarkdown(caseId: string, content: string) {
  const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${filenameBase(caseId)}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

async function downloadPdf(caseId: string, content: string) {
  const { jsPDF } = await import("jspdf");
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const margin = 48;
  const pageW = doc.internal.pageSize.getWidth();
  const pageH = doc.internal.pageSize.getHeight();
  let y = margin;
  doc.setFont("helvetica", "bold").setFontSize(14);
  doc.text("MedAssist Clinical Report", margin, y);
  y += 22;
  doc.setFont("helvetica", "normal").setFontSize(10);
  for (const para of content.split("\n")) {
    const lines = doc.splitTextToSize(para || " ", pageW - margin * 2);
    for (const line of lines) {
      if (y > pageH - margin) {
        doc.addPage();
        y = margin;
      }
      doc.text(line, margin, y);
      y += 14;
    }
  }
  doc.save(`${filenameBase(caseId)}.pdf`);
}

export default function ReportTab({ caseId }: { caseId: string }) {
  const qc = useQueryClient();
  const { data: report, isLoading } = useQuery({
    queryKey: ["report", caseId],
    queryFn: () => api.getReport(caseId),
  });
  // Same query key ExercisesTab uses — shares its cache instead of a second
  // fetch when the plan was already generated. Once the report exists, its
  // exercise plan (if any) is appended so print/.md/PDF all carry both.
  const { data: plan } = useQuery({
    queryKey: ["exercise-plan", caseId],
    queryFn: () => api.getExercisePlan(caseId),
  });

  const [content, setContent] = useState("");
  const [mode, setMode] = useState<"preview" | "edit">("preview");
  const [status, setStatus] = useState<"idle" | "saving" | "saved">("idle");
  const hydrated = useRef<string | null>(null);

  // Hydrate the editor once when the report for this case arrives.
  useEffect(() => {
    if (report && hydrated.current !== caseId) {
      setContent(report.content);
      hydrated.current = caseId;
    }
  }, [report, caseId]);

  const generate = useMutation({
    mutationFn: () => api.generateReport(caseId),
    onSuccess: (r) => {
      setContent(r.content);
      hydrated.current = caseId;
      qc.setQueryData(["report", caseId], r);
    },
  });

  const save = useMutation({
    mutationFn: (c: string) => api.saveReport(caseId, c),
    onMutate: () => setStatus("saving"),
    onSuccess: (r) => {
      qc.setQueryData(["report", caseId], r);
      setStatus("saved");
    },
  });

  function persistIfDirty() {
    if (report && content !== report.content) save.mutate(content);
  }

  const hasReport = report != null || generate.isSuccess;
  // What gets printed/downloaded: the editable report text plus the exercise
  // plan appended read-only (the plan is generated separately in the
  // Exercises tab and isn't part of the saved report content itself).
  const exportContent = plan ? `${content}\n\n${exercisePlanMarkdown(plan)}` : content;

  if (isLoading) {
    return (
      <div className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-3xl space-y-3 rounded-xl border border-line bg-card/40 px-8 py-7">
          <div className="skeleton h-5 w-40" />
          <div className="skeleton h-3 w-full" />
          <div className="skeleton h-3 w-11/12" />
          <div className="skeleton h-3 w-4/5" />
          <div className="skeleton mt-5 h-5 w-48" />
          <div className="skeleton h-3 w-full" />
          <div className="skeleton h-3 w-10/12" />
        </div>
      </div>
    );
  }

  if (!hasReport) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
        <p className="max-w-sm text-sm text-body">
          Generate a structured clinical report (Summary, Key Findings, Possible
          Diagnoses, Recommendations) from this case’s history, documents, and
          findings.
        </p>
        <button
          onClick={() => generate.mutate()}
          disabled={generate.isPending}
          className="rounded-lg bg-medical-fill px-4 py-2.5 text-sm font-semibold text-on-accent transition hover:bg-medical-fill-hover active:scale-[0.99] disabled:opacity-50"
        >
          {generate.isPending ? "Generating…" : "Generate Report"}
        </button>
        {generate.isError && (
          <p className="text-xs text-critical">
            {(generate.error as Error).message}
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col">
      <div className="glass flex items-center justify-between gap-3 border-b border-line px-4 py-2">
        <div className="flex items-center gap-3">
          {/* Preview / Edit toggle */}
          <div className="flex rounded-lg border border-line p-0.5">
            {(["preview", "edit"] as const).map((m) => (
              <button
                key={m}
                onClick={() => {
                  if (m === "preview") persistIfDirty();
                  setMode(m);
                }}
                className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize transition ${
                  mode === m
                    ? "bg-medical/15 text-medical"
                    : "text-body hover:text-heading"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
          <button
            onClick={() => generate.mutate()}
            disabled={generate.isPending}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-medium text-heading transition hover:bg-card-2 disabled:opacity-50"
          >
            {generate.isPending ? "Regenerating…" : "Regenerate"}
          </button>
          <span className="text-xs text-body">
            {status === "saving" && "Saving…"}
            {status === "saved" && <span className="text-success">Saved ✓</span>}
          </span>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => downloadMarkdown(caseId, exportContent)}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-medium text-heading transition hover:bg-card-2"
          >
            Download .md
          </button>
          <button
            onClick={() => downloadPdf(caseId, exportContent)}
            className="rounded-md bg-medical-fill px-3 py-1.5 text-xs font-semibold text-on-accent transition hover:bg-medical-fill-hover"
          >
            Download PDF
          </button>
        </div>
      </div>

      {mode === "preview" ? (
        <div className="flex-1 overflow-y-auto p-6">
          <article className="mx-auto max-w-3xl rounded-xl border border-line bg-card/40 px-8 py-7">
            <Markdown>{content}</Markdown>
          </article>
          {plan && (
            <article className="mx-auto mt-4 max-w-3xl rounded-xl border border-line bg-card/40 px-8 py-7">
              <Markdown>{exercisePlanMarkdown(plan)}</Markdown>
            </article>
          )}
        </div>
      ) : (
        <textarea
          value={content}
          onChange={(e) => {
            setContent(e.target.value);
            setStatus("idle");
          }}
          onBlur={persistIfDirty}
          spellCheck={false}
          className="flex-1 resize-none bg-canvas p-6 font-mono text-sm leading-relaxed text-heading outline-none"
        />
      )}
    </div>
  );
}
