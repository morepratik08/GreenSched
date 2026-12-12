import { expect, test } from "@playwright/test";

test("simulation populates dashboard, server and job pages", async ({ page }) => {
  await page.goto("/#simulation");
  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(page.getByText("Completed / requested")).toBeVisible();
  await page.getByRole("button", { name: /Dashboard/ }).click();
  await expect(page).toHaveURL(/#dashboard$/);
  await expect(page.locator(".bar-column")).toHaveCount(4);
  await page.getByRole("button", { name: "View all jobs" }).click();
  await expect(page).toHaveURL(/#jobs$/);
  await expect(page.getByRole("table", { name: "Simulation jobs" }).locator("tbody tr")).toHaveCount(10);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Jobs in the latest simulation" })).toBeVisible();
});

test("archived results and current custom timelines use the API", async ({ page }) => {
  await page.goto("/#comparison");
  await expect(page.getByRole("table", { name: "Confirmation results by training seed" }).locator("tbody tr")).toHaveCount(9);
  await page.getByRole("combobox", { name: "Scenario", exact: true }).selectOption("custom");
  await page.getByText("Workload and renewable settings").click();
  await page.getByLabel("Horizon (s)", { exact: true }).fill("1");
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Job timeline" })).toBeVisible();
  await page.getByRole("combobox", { name: "Job", exact: true }).selectOption("9");
  await expect(page.locator(".replay-lane").first()).toContainText("unreleased");
});

test("saved replay runs all seven packaged policies", async ({ request }) => {
  const response = await request.get("/api/replays/low_load", { timeout: 40_000 });
  expect(response.ok(), (await response.text()).slice(0, 300)).toBeTruthy();
  const replay = await response.json();
  expect(replay.config.dispatch_mode).toBe("single");
  expect(Object.keys(replay.policies)).toHaveLength(7);
  expect(replay.policies.edf.on_time_jobs).toBe(31);
  expect(replay.policies.renewable_edf.on_time_jobs).toBe(31);
});

test("dashboard recovers from invalid saved results", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("greensched_latest_results", "invalid JSON"));
  await page.goto("/#dashboard");
  await expect(page.getByText("Run a simulation to see job, server, and energy results here.")).toBeVisible();
});
