// Theme preference: "light" | "dark" | "system". The resolved theme is stamped
// on <html data-theme="light|dark"> — CSS only ever sees the resolved value,
// so globals.css needs a single dark block (see app/layout.tsx for the
// no-flash inline script, which must agree with STORAGE_KEY below).
export type ThemePref = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";

export const STORAGE_KEY = "medassist-theme";
export const THEME_PREFS: ThemePref[] = ["light", "dark", "system"];

export function readPref(): ThemePref {
  try {
    const v = localStorage.getItem(STORAGE_KEY);
    return v === "light" || v === "dark" ? v : "system";
  } catch {
    return "system";
  }
}

export function systemTheme(): ResolvedTheme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function resolve(pref: ThemePref): ResolvedTheme {
  return pref === "system" ? systemTheme() : pref;
}

export function applyPref(pref: ThemePref): void {
  document.documentElement.setAttribute("data-theme", resolve(pref));
  try {
    if (pref === "system") localStorage.removeItem(STORAGE_KEY);
    else localStorage.setItem(STORAGE_KEY, pref);
  } catch {
    /* storage unavailable (private mode) — theme still applies for this page */
  }
  listeners.forEach((l) => l());
}

// External-store plumbing for useSyncExternalStore: the preference lives in
// localStorage, which the server can't read, so components hydrate with the
// server snapshot ("system") and re-render to the real value — no hydration
// mismatch. Also picks up changes made in another tab.
const listeners = new Set<() => void>();

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

export function getServerSnapshot(): ThemePref {
  return "system";
}

// Runs in <head> before first paint (Next.js "preventing flash" guide).
// Keep dependency-free and in sync with readPref()/resolve() above.
export const THEME_INIT_SCRIPT = `(function(){try{var k="${STORAGE_KEY}",p=localStorage.getItem(k);var t=(p==="light"||p==="dark")?p:(window.matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light");document.documentElement.setAttribute("data-theme",t)}catch(e){}})()`;
