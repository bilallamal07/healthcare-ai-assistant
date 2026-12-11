"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { displayExerciseName } from "@/lib/exerciseDisplayName";
import type { Exercise } from "@/lib/types";

export default function ExerciseCard({
  exercise,
  index,
  sets,
  reps,
}: {
  exercise: Exercise;
  index: number;
  sets: number;
  reps: string;
}) {
  const [playing, setPlaying] = useState(false);
  const [showSteps, setShowSteps] = useState(false);
  const hasAnimation = Boolean(exercise.gif_url);

  const media = (
    <>
      {/* Plain <img>: the GIF must animate and the source is the local
          backend, so next/image optimisation adds nothing here. */}
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={api.mediaUrl(playing && exercise.gif_url ? exercise.gif_url : exercise.image_url)}
        alt={displayExerciseName(exercise.name)}
        loading="lazy"
        className="h-full w-full object-contain dark:brightness-90"
      />
      {hasAnimation && (
        <span className="absolute bottom-2 right-2 rounded-md bg-canvas/85 px-2 py-0.5 text-[11px] font-medium text-heading">
          {playing ? "■ Still" : "▶ Play"}
        </span>
      )}
      <span className="absolute left-2 top-2 flex h-6 w-6 items-center justify-center rounded-full bg-medical-fill text-xs font-bold text-on-accent">
        {index + 1}
      </span>
    </>
  );

  return (
    <div className="animate-rise flex flex-col overflow-hidden rounded-xl border border-line bg-card/60 transition hover:bg-card">
      {hasAnimation ? (
        <button
          type="button"
          onClick={() => setPlaying((p) => !p)}
          title={playing ? "Show still image" : "Play animation"}
          className="relative aspect-square w-full bg-card-2"
        >
          {media}
        </button>
      ) : (
        <div className="relative aspect-square w-full bg-card-2">{media}</div>
      )}

      <div className="flex flex-1 flex-col gap-2 p-3.5">
        <div>
          <p className="text-sm font-semibold capitalize text-medical">{displayExerciseName(exercise.name)}</p>
          <p className="mt-0.5 text-xs capitalize text-muted">
            {exercise.body_part} · {exercise.target}
            {exercise.secondary_muscles.length > 0 &&
              ` · also ${exercise.secondary_muscles.join(", ")}`}
          </p>
        </div>

        <p className="text-xs text-body">
          <span className="font-semibold text-heading">
            {sets} × {reps}
          </span>{" "}
          · no equipment
        </p>

        <button
          type="button"
          onClick={() => setShowSteps((s) => !s)}
          className="self-start text-xs font-medium text-accent hover:underline"
        >
          {showSteps ? "Hide steps" : `How to do it (${exercise.steps.length} steps)`}
        </button>
        {showSteps && (
          <ol className="ml-4 list-decimal space-y-1 text-xs leading-relaxed text-body marker:text-muted">
            {exercise.steps.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
