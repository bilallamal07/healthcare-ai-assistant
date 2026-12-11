"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import ExerciseCard from "./ExerciseCard";

export default function ExercisesTab({ caseId }: { caseId: string }) {
  const qc = useQueryClient();
  const { data: plan, isLoading } = useQuery({
    queryKey: ["exercise-plan", caseId],
    queryFn: () => api.getExercisePlan(caseId),
  });
  // Same key the Report tab uses, so this is usually already cached. Used only
  // to nudge the clinician to write the diagnosis first.
  const { data: report } = useQuery({
    queryKey: ["report", caseId],
    queryFn: () => api.getReport(caseId),
  });

  const generate = useMutation({
    mutationFn: () => api.generateExercisePlan(caseId),
    onSuccess: (p) => qc.setQueryData(["exercise-plan", caseId], p),
  });

  if (isLoading) {
    return (
      <div className="flex-1 overflow-y-auto p-6">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <div key={i} className="skeleton h-64" />
          ))}
        </div>
      </div>
    );
  }

  if (!plan) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center gap-3 p-8 text-center">
        <p className="max-w-sm text-sm text-body">
          Build a body-weight home exercise programme for this patient. MedGemma
          chooses the areas to train and avoid from the case history, findings
          and report; the exercises come from a catalog of no-equipment, low-impact
          movements with step-by-step instructions and animations.
        </p>
        {report == null && (
          <p className="max-w-sm text-xs text-warn">
            Tip: generate the Report first so the plan is built around the
            possible diagnoses.
          </p>
        )}
        <button
          onClick={() => generate.mutate()}
          disabled={generate.isPending}
          className="rounded-lg bg-medical-fill px-4 py-2.5 text-sm font-semibold text-on-accent transition hover:bg-medical-fill-hover active:scale-[0.99] disabled:opacity-50"
        >
          {generate.isPending ? "Generating…" : "Generate home exercise plan"}
        </button>
        {generate.isError && (
          <p className="text-xs text-critical">{(generate.error as Error).message}</p>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col">
      <div className="glass flex items-center justify-between gap-3 border-b border-line px-4 py-2">
        <p className="text-xs text-body">
          {plan.exercises.length} exercise{plan.exercises.length === 1 ? "" : "s"} ·
          body weight only · updated {new Date(plan.updated_at).toLocaleString()}
        </p>
        <div className="flex items-center gap-3">
          {generate.isError && (
            <span className="text-xs text-critical">
              {(generate.error as Error).message}
            </span>
          )}
          <button
            onClick={() => generate.mutate()}
            disabled={generate.isPending}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-medium text-heading transition hover:bg-card-2 disabled:opacity-50"
          >
            {generate.isPending ? "Regenerating…" : "Regenerate"}
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-5xl space-y-6">
          {!plan.suitable && (
            <section className="rounded-xl border border-critical/40 bg-critical/10 p-4">
              <p className="text-sm font-semibold text-heading">
                Exercise not advised right now
              </p>
              <p className="mt-1 text-sm text-body">{plan.notes || plan.summary}</p>
            </section>
          )}

          <section className="rounded-xl border border-line bg-card/40 p-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">
              Programme
            </h3>
            {plan.summary && <p className="mt-2 text-[15px] text-heading">{plan.summary}</p>}

            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              <Chip tone="neutral">
                {plan.sets} sets × {plan.reps}
              </Chip>
              <Chip tone="neutral">{plan.frequency_per_week}× per week</Chip>
              {plan.target_areas.map((a) => (
                <Chip key={`t-${a}`} tone="target">
                  {a}
                </Chip>
              ))}
              {plan.avoid_areas.map((a) => (
                <Chip key={`a-${a}`} tone="avoid">
                  avoid {a}
                </Chip>
              ))}
            </div>

            {plan.precautions.length > 0 && (
              <div className="mt-4">
                <p className="text-xs font-semibold uppercase tracking-wide text-warn">
                  Precautions
                </p>
                <ul className="mt-1 ml-5 list-disc space-y-1 text-sm text-body marker:text-warn">
                  {plan.precautions.map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              </div>
            )}
            {plan.suitable && plan.notes && (
              <p className="mt-3 text-sm text-body">{plan.notes}</p>
            )}
          </section>

          {plan.exercises.length > 0 && (
            <section>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">
                Exercises ({plan.exercises.length})
              </h3>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {plan.exercises.map((e, i) => (
                  <ExerciseCard
                    key={e.id}
                    exercise={e}
                    index={i}
                    sets={plan.sets}
                    reps={plan.reps}
                  />
                ))}
              </div>
            </section>
          )}

          <p className="text-xs italic text-muted">
            AI-suggested programme for clinician review — not a prescription.
            Confirm suitability against the patient’s condition before sharing,
            and advise the patient to stop and seek care if symptoms worsen.
          </p>
        </div>
      </div>
    </div>
  );
}

function Chip({
  tone,
  children,
}: {
  tone: "neutral" | "target" | "avoid";
  children: React.ReactNode;
}) {
  const cls =
    tone === "target"
      ? "bg-medical/10 text-medical"
      : tone === "avoid"
        ? "bg-critical/10 text-critical"
        : "bg-card-2 text-heading";
  return (
    <span className={`rounded px-2 py-0.5 font-medium capitalize ${cls}`}>{children}</span>
  );
}
