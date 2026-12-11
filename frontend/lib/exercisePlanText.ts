import { displayExerciseName } from "./exerciseDisplayName";
import type { ExercisePlan } from "./types";

function cap(s: string): string {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
}

/**
 * Renders an exercise plan as a Markdown section, in the same shape as the
 * "6 exercises · body weight only · updated …" summary line + programme +
 * exercise list already shown in ExercisesTab — reused verbatim so the
 * Report tab's preview, .md download, and PDF download all show the exact
 * same exercise-plan content instead of three independently-maintained copies.
 *
 * Plain Markdown, not JSX: the Report preview renders it through the shared
 * <Markdown> component (real headings/bold/lists), while the .md download
 * writes it as-is and the PDF download dumps it as plain text lines — the
 * same two-tier fidelity the AI-generated report text already gets today.
 */
export function exercisePlanMarkdown(plan: ExercisePlan): string {
  const updated = new Date(plan.updated_at).toLocaleString();

  if (!plan.suitable) {
    return [
      "## Home Exercise Plan",
      "",
      `_Updated ${updated}._`,
      "",
      "**Exercise not advised right now.**",
      "",
      plan.notes || plan.summary,
    ].join("\n");
  }

  const lines: string[] = [
    "## Home Exercise Plan",
    "",
    `${plan.exercises.length} exercise${plan.exercises.length === 1 ? "" : "s"} · body weight only · updated ${updated}`,
    "",
  ];

  if (plan.summary) lines.push(plan.summary, "");

  lines.push(
    `**Dose:** ${plan.sets} sets × ${plan.reps}, ${plan.frequency_per_week}× per week`,
  );
  if (plan.target_areas.length) {
    lines.push(`**Target areas:** ${plan.target_areas.map(cap).join(", ")}`);
  }
  if (plan.avoid_areas.length) {
    lines.push(`**Avoid:** ${plan.avoid_areas.map(cap).join(", ")}`);
  }
  lines.push("");

  if (plan.precautions.length) {
    lines.push("### Precautions");
    for (const p of plan.precautions) lines.push(`- ${p}`);
    lines.push("");
  }

  if (plan.notes) lines.push(plan.notes, "");

  if (plan.exercises.length) {
    lines.push("### Exercises", "");
    plan.exercises.forEach((e, i) => {
      const muscles = [cap(e.body_part), cap(e.target)].join(" / ");
      lines.push(
        `${i + 1}. **${cap(displayExerciseName(e.name))}** — ${muscles} — ${plan.sets} × ${plan.reps}`,
      );
      for (const step of e.steps) lines.push(`   - ${step}`);
      lines.push("");
    });
  }

  return lines.join("\n").trimEnd();
}
