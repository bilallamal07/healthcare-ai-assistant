/**
 * The catalog tags a handful of exercise names with a trailing "(male)" or
 * "(female)" — 29 and 4 of 1,324, respectively (verified 2026-09-15). The
 * label describes the illustration's demonstrator, not the exercise itself:
 * the movement and muscles are identical either way, and there's no clinical
 * reason to show it to a patient. 21 of those 29 "(male)"-tagged exercises
 * are in the home-suitable pool the Exercise Plan feature actually selects
 * from, so a patient's plan can literally show a card titled e.g. "Arms
 * Overhead Full Sit-Up (Male)" — confirmed live, not hypothetical.
 *
 * This strips the tag for display only; the underlying data keeps it (it's
 * still a useful audit trail — see gender.py in scripts/exercise_pipeline).
 * It does NOT change which illustration is shown — that's a separate, much
 * bigger question about the source dataset's art style (see
 * scripts/exercise_pipeline/README.md and tasks/todo.md, 2026-09-15).
 */
const GENDER_TAG_RE = /\s*\((male|female)\)\s*$/i;

export function displayExerciseName(name: string): string {
  return name.replace(GENDER_TAG_RE, "").trim();
}
