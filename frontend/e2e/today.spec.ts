// Run by scripts/browser-test.sh: the stack is loaded from the saved sansad.in calendar of
// 18 Dec 2026 and the papers saved on 19 Dec 2026. Today shows one of four states, each on
// its own day: a test tagged with a state runs with the clock stopped on that state's day
// (see the script); the others run on 18 Dec 2026, 09:00 IST, outside any Session.
import { expect, type Page, test } from "@playwright/test";

const SANSAD_TV_1 = "https://www.youtube.com/embed/fXlNWqFc6q8";
const CALENDAR_NOTE = "cannot tell whether the House is sitting at this moment";

async function papersFrom(page: Page): Promise<string[]> {
  return page.locator(".papers a.btn").evaluateAll((links) => links.map((a) => a.getAttribute("href") ?? ""));
}

test("Outside any Session, Today names the next Session, credits its sources and offers to report an error", async ({
  page,
  baseURL,
}) => {
  await page.goto("/");

  await expect(page.getByText("Is the Lok Sabha sitting today?")).toBeVisible();
  await expect(page.getByText("No. No Session is underway.")).toBeVisible();
  await expect(page.getByText("Friday, 18 December 2026", { exact: true })).toBeVisible();
  await expect(page.getByText(CALENDAR_NOTE)).toBeVisible();
  await expect(page.getByText("When does it sit next?")).toBeVisible();
  await expect(page.getByText("Session 9: 21–30 Dec 2026")).toBeVisible();
  await expect(page.getByText("First Sitting day: Monday, 21 December 2026 · In 3 days")).toBeVisible();
  // On 19 Dec its calendar of papers listed none of its papers yet. (When it was last read
  // depends on the other tests' days: the Sitting day's test reads it again.)
  await expect(page.getByText("What do we know so far?")).toBeVisible();
  await expect(page.getByText(/^Nothing is published for it yet, as of .* IST\.$/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Watch Sansad TV 1" })).toHaveCount(0);

  await expect(page.getByRole("link", { name: /Source: Lok Sabha Secretariat/ }).first()).toHaveAttribute(
    "href",
    "https://sansad.in/api_ls/business/AllLoksabhaAndSessionDates",
  );
  await expect(page.getByText("Calendar as fetched on 18 Dec 2026, 09:00 IST")).toBeVisible();
  await expect(page.getByText(/^Day’s papers as fetched on /)).toBeVisible();

  const report = new URL((await page.getByRole("link", { name: "Report an error" }).getAttribute("href")) ?? "");
  expect(`${report.origin}${report.pathname}`).toBe("https://github.com/ark4u/DOGE/issues/new");
  expect(report.searchParams.get("body")).toContain(`Page: ${baseURL}/`);
});

test(
  "On a Sitting day, Today offers Sansad TV 1 and shows the papers and hours still to come",
  { tag: "@sitting-day" },
  async ({ page }) => {
    await page.goto("/");

    await expect(page.getByText("Yes, today is a Sitting day.")).toBeVisible();
    await expect(page.getByText("Monday, 21 December 2026 · Session 9 · Sitting day 1 of 7")).toBeVisible();
    await expect(page.getByText(CALENDAR_NOTE)).toBeVisible();

    // The address comes from sansad.in's own settings; the player loads only when tapped.
    const watch = page.getByRole("link", { name: "Watch Sansad TV 1" });
    await expect(watch).toHaveAttribute("href", SANSAD_TV_1);
    await expect(page.locator("iframe")).toHaveCount(0);
    await watch.click();
    await expect(page.locator("iframe[title='Sansad TV 1, live']")).toHaveAttribute("src", `${SANSAD_TV_1}?autoplay=1`);

    // The day's papers as sansad.in listed them on 19 Dec: none of them yet.
    await expect(page.getByText("What is planned for today?")).toBeVisible();
    await expect(page.locator(".btn.wait")).toHaveText(
      ["List of Business", "Bulletin Part I", "Bulletin Part II"].map(
        (paper) => new RegExp(`^${paper}\\s*Not published yet, as of 21 Dec 2026, 11:30 IST$`),
      ),
    );
    await expect(page.getByText("What has been said so far?")).toBeVisible();
    await expect(page.locator(".chip.wait")).toHaveText([
      "11:00–12:00, not yet",
      "12:00–13:00, not yet",
      "13:00–14:00, not yet",
      "14:00–15:00, not yet",
      "15:00–16:00, not yet",
      "16:00–17:00, not yet",
      "17:00–18:00, not yet",
    ]);
    await expect(
      page.getByText(/Sansad TV 1’s address from sansad.in’s settings, as fetched on 18 Dec 2026/),
    ).toBeVisible();
    await expect(page.getByText("When does it sit next?")).toHaveCount(0);
  },
);

test(
  "On a day without a Sitting within a Sitting period, Today names the next Sitting and its papers",
  { tag: "@no-sitting" },
  async ({ page }) => {
    await page.goto("/");

    // Session 8's calendar listed 2 Dec 2026, but the House did not sit that day.
    await expect(page.getByText("No. Session 8 is underway, but the House does not sit today.")).toBeVisible();
    await expect(page.getByText("Wednesday, 2 December 2026 · Session 8", { exact: true })).toBeVisible();
    await expect(page.getByText("Sitting period 2, 30 Nov – 3 Dec 2026")).toBeVisible();
    await expect(page.getByText(CALENDAR_NOTE)).toBeVisible();
    await expect(page.getByText("Thursday, 3 December 2026")).toBeVisible();
    await expect(page.getByText("Tomorrow", { exact: true })).toBeVisible();

    await expect(page.getByText("What do we know so far?")).toBeVisible();
    const lob = page.getByRole("link", { name: /^List of Business/ });
    await expect(lob).toContainText("First seen 2 Dec 2026, 09:00 IST");
    await expect(lob).toHaveAttribute(
      "href",
      "https://sansad.in/getFile/dms/fetch/face35de-6271-45d2-af6d-b1ff586bf55e?source=dsp2",
    );
    await expect(page.getByRole("link", { name: /^Bulletin Part I\b/ })).toBeVisible();
    await expect(page.getByRole("link", { name: /^Bulletin Part II/ })).toBeVisible();
    await expect(page.getByRole("link", { name: "Watch Sansad TV 1" })).toHaveCount(0);
  },
);

test("In a Recess, Today names the first Sitting after it", { tag: "@recess" }, async ({ page }) => {
  await page.goto("/");

  await expect(page.getByText("No. Session 4 is in a Recess.")).toBeVisible();
  await expect(
    page.getByText("The Recess runs 14 Feb – 9 Mar 2025, between its Sitting periods 1 and 2."),
  ).toBeVisible();
  await expect(page.getByText(CALENDAR_NOTE)).toBeVisible();
  await expect(page.getByText("Monday, 10 March 2025")).toBeVisible();
  await expect(page.getByText("In 3 days", { exact: true })).toBeVisible();
  expect(await papersFrom(page)).toHaveLength(3);
  await expect(page.getByRole("link", { name: /^List of Business/ })).toContainText("First seen 7 Mar 2025, 10:00 IST");
});

test("A Sitting's page lists the papers and uncorrected debates Today listed for it", async ({ page }) => {
  await page.goto("/sittings/2026-12-01");

  await expect(page.getByRole("heading", { name: "Tuesday, 1 December 2026" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Official papers" })).toBeVisible();
  expect(
    await page
      .locator(".papers a.btn")
      .evaluateAll((links) => links.map((a) => a.querySelector("span")?.firstChild?.textContent ?? "")),
  ).toEqual([
    "List of Business",
    "Revised List of Business",
    "Supplementary List of Business 1",
    "Bulletin Part I",
    "Bulletin Part II",
  ]);
  await expect(page.getByRole("link", { name: /^List of Business/ })).toContainText("First seen 2 Dec 2026, 09:00 IST");
  await expect(page.getByRole("heading", { name: "Uncorrected debates" })).toBeVisible();
  await expect(page.getByRole("link", { name: /^11:00–12:00/ })).toHaveAttribute(
    "href",
    "https://sansad.in/getFile/dms/fetch/e1ae313f-c93b-4e0a-913a-dcdb289e75ff?source=dsp2",
  );
  await expect(page.locator(".chips a")).toHaveCount(10); // nine hours and the full day
  await expect(page.locator(".chip.wait")).toHaveCount(0);
  await expect(page.getByText("Uncorrected debates as fetched on 2 Dec 2026, 09:00 IST")).toBeVisible();
});
