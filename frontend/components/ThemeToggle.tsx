"use client";

import { useEffect, useSyncExternalStore } from "react";
import {
  applyPref,
  getServerSnapshot,
  readPref,
  subscribe,
  THEME_PREFS,
  type ThemePref,
} from "@/lib/theme";

const LABEL: Record<ThemePref, string> = {
  light: "Light",
  dark: "Dark",
  system: "System",
};

export default function ThemeToggle() {
  // The page theme is already correct before paint (inline script in
  // app/layout.tsx); this only drives which option is highlighted. Reading
  // localStorage in a lazy useState caused a hydration mismatch that React
  // refuses to patch, so the preference is read through an external store
  // with a server snapshot instead.
  const pref = useSyncExternalStore(subscribe, readPref, getServerSnapshot);

  // Follow OS changes while on "System".
  useEffect(() => {
    if (pref !== "system") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyPref("system");
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [pref]);

  function choose(next: ThemePref) {
    applyPref(next); // stores + stamps <html>; notifies this store
  }

  return (
    <div
      role="group"
      aria-label="Colour theme"
      className="flex rounded-lg border border-line p-0.5"
    >
      {THEME_PREFS.map((p) => (
        <button
          key={p}
          type="button"
          onClick={() => choose(p)}
          aria-pressed={pref === p}
          className={`rounded-md px-2 py-1 text-xs font-medium transition ${
            pref === p
              ? "bg-medical/15 text-medical"
              : "text-body hover:bg-card-2 hover:text-heading"
          }`}
        >
          {LABEL[p]}
        </button>
      ))}
    </div>
  );
}
