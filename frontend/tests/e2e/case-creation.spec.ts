import { test, expect } from "@playwright/test";

// Covers the flow you were re-verifying by hand via Playwright MCP:
// + New Case -> fill patient intake -> autosave-on-blur -> reload -> re-hydrated.
// Selectors below are taken directly from Sidebar.tsx / ContextPanel.tsx, not guessed.
//
// This may run against your real dev backend (see scripts/check.sh), so it deletes
// the case it creates via DELETE /cases/{id} once the assertions are done — no
// leftover "E2E Test Case" entries in medassist.db.

const BACKEND_URL = process.env.MEDASSIST_BACKEND_URL ?? "http://127.0.0.1:8000";

test("create a case and its intake fields persist across reload", async ({
  page,
  request,
}) => {
  await page.goto("/");

  const createResponse = page.waitForResponse(
    (res) => res.url().endsWith("/cases") && res.request().method() === "POST"
  );
  await page.getByRole("button", { name: "+ New Case" }).click();
  const created = await (await createResponse).json();
  const caseId: string = created.id;

  try {
    const title = `E2E Test Case ${Date.now()}`;
    await page.getByLabel("Case Title").fill(title);
    await page.getByLabel("Case Title").blur();

    await page.getByLabel("Age").fill("42");
    await page.getByLabel("Age").blur();

    await page.getByLabel("Gender").selectOption("male");

    await page
      .getByLabel("Brief History")
      .fill("Presenting with intermittent chest pain, E2E smoke test.");
    await page.getByLabel("Brief History").blur();

    // Sidebar case list should reflect the new title once the case query invalidates.
    await expect(page.getByText(title)).toBeVisible();

    await page.reload();

    // Re-select the case (page reload drops the in-memory selection) and confirm
    // the autosaved fields actually round-tripped through the backend.
    await page.getByText(title).click();
    await expect(page.getByLabel("Case Title")).toHaveValue(title);
    await expect(page.getByLabel("Age")).toHaveValue("42");
    await expect(page.getByLabel("Gender")).toHaveValue("male");
    await expect(page.getByLabel("Brief History")).toHaveValue(
      "Presenting with intermittent chest pain, E2E smoke test."
    );
  } finally {
    await request.delete(`${BACKEND_URL}/cases/${caseId}`);
  }
});
