<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

# Design principles (MedAssist UI)

For healthcare_ai_assistant, "modern" means **clean, calm, trustworthy, accessible,
low cognitive load** — not just trendy. Calm + accessible + trustworthy beats
"flashy modern" every time.

Apply this to every UI change:

- Prefer quiet surfaces over glows, gradients and blur. Motion only where it
  explains state (loading, streaming), never as decoration.
- Contrast is a requirement, not a polish step: body text AAA where possible,
  every label and control at least WCAG AA (4.5:1). Check it, don't assume it.
- Status colours carry meaning (red = critical, amber = caution, green = normal).
  Never reuse them for branding or decoration.
- One idea per view. Cut anything the clinician doesn't need to decide or act.
- Clinical numerals: slashed zero + tabular figures stay on.
- Light and dark are both first-class. Never hardcode a colour in a component:
  use the semantic tokens (`text-on-accent` for text on solid fills, never
  `text-white`). For a dark-only tweak use the `dark:` variant (it follows
  `<html data-theme>`, not the OS). Check contrast in both themes before
  calling a change done.
- A token that adapts per theme for legibility AS TEXT (e.g. `medical`/`critical`,
  lightened in dark mode so they read on dark cards) is not automatically safe as
  a solid FILL — a lightened token paired with dark `on-accent` text can pass the
  WCAG contrast formula and still look muddy/"not visible" (real bug, caught by
  the user on the dark-mode chat bubble and every solid button). Solid clickable
  fills (buttons, the chat bubble, solid badges) use the constant `*-fill` tokens
  (`medical-fill`, `medical-fill-hover`, `critical-fill`) instead, which stay the
  same saturated colour in both themes so `on-accent` (white) never needs to flip.
