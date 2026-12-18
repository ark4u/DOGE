// Run by scripts/browser-test.sh: the stack is loaded from the saved sansad.in calendar of
// 18 Dec 2026 and the papers saved on 19 Dec 2026. Today shows one of four states, each on
// its own day: a test tagged with a state runs with the clock stopped on that state's day
// (see the script); the others run on 18 Dec 2026, 09:00 IST, outside any Session.
import { expect, test } from "@playwright/test";

const SANSAD_TV_1 = "https://www.youtube.com/embed/fXlNWqFc6q8";
const CALENDAR_NOTE = "cannot tell whether the House is sitting at this moment";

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
  // depends on the other tests' days: the Sitting day's run reads it again.)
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
    await expect(page.getByTitle("Sansad TV 1, live")).toHaveCount(0);
    await watch.click();
    await expect(page.getByTitle("Sansad TV 1, live")).toHaveAttribute("src", `${SANSAD_TV_1}?autoplay=1`);

    // The day's papers as sansad.in listed them on 19 Dec: none of them yet.
    await expect(page.getByRole("list", { name: "What is planned for today?" }).getByRole("listitem")).toHaveText(
      ["List of Business", "Bulletin Part I", "Bulletin Part II"].map(
        (paper) => new RegExp(`^${paper}\\s*Not published yet, as of 21 Dec 2026, 11:30 IST$`),
      ),
    );
    await expect(page.getByRole("list", { name: "What has been said so far?" }).getByRole("listitem")).toHaveText([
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

    // A Sunday in the Budget Session 2025, between the Budget on Saturday 1 Feb and Monday.
    await expect(page.getByText("No. Session 4 is underway, but the House does not sit today.")).toBeVisible();
    await expect(page.getByText("Sunday, 2 February 2025 · Session 4", { exact: true })).toBeVisible();
    await expect(page.getByText("Sitting period 1, 31 Jan – 13 Feb 2025")).toBeVisible();
    await expect(page.getByText(CALENDAR_NOTE)).toBeVisible();
    await expect(page.getByText("Monday, 3 February 2025")).toBeVisible();
    await expect(page.getByText("Tomorrow", { exact: true })).toBeVisible();

    const known = page.getByRole("list", { name: "What do we know so far?" }).getByRole("link");
    await expect(known).toHaveText([
      /^List of Business\s*First seen 2 Feb 2025, 10:00 IST/,
      /^Revised List of Business/,
      /^Bulletin Part I(?!I)/,
      /^Bulletin Part II/,
    ]);
    await expect(known.first()).toHaveAttribute(
      "href",
      "https://sansad.in/getFile/dms/fetch/deb8165c-7973-4e78-863d-42038844c756?source=dsp2",
    );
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
  await expect(page.getByRole("list", { name: "What do we know so far?" }).getByRole("link")).toHaveText([
    /^List of Business\s*First seen 7 Mar 2025, 10:00 IST/,
    /^Bulletin Part I(?!I)/,
    /^Bulletin Part II/,
  ]);
});

test("A Sitting's page lists the papers and uncorrected debates Today listed for it", async ({ page }) => {
  // Read on the evening of 1 Dec 2026, as the refresh would have.
  await page.goto("/sittings/2026-12-01");

  await expect(page.getByRole("heading", { name: "Tuesday, 1 December 2026" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Official papers" }).getByRole("link")).toHaveText([
    /^List of Business\s*First seen 1 Dec 2026, 21:00 IST/,
    /^Revised List of Business/,
    /^Supplementary List of Business 1/,
    /^Bulletin Part I(?!I)/,
    /^Bulletin Part II/,
  ]);
  const debates = page.getByRole("list", { name: "Uncorrected debates" });
  await expect(debates.getByRole("link")).toHaveCount(10); // nine hours and the full day
  await expect(debates.getByRole("link", { name: /^11:00–12:00/ })).toHaveAttribute(
    "href",
    "https://sansad.in/getFile/dms/fetch/e1ae313f-c93b-4e0a-913a-dcdb289e75ff?source=dsp2",
  );
  await expect(debates.getByRole("link", { name: /^11:00–12:00/ })).toContainText("seen 21:00 IST");
  await expect(debates.getByText(/not yet$/)).toHaveCount(0);
  await expect(page.getByText("Uncorrected debates as fetched on 1 Dec 2026, 21:00 IST")).toBeVisible();
});

test("Papers first read after their day say when they came out is not known", async ({ page }) => {
  // 30 Nov 2026 was first read on 1 Dec, as a back-fill reads every past Sitting.
  await page.goto("/sittings/2026-11-30");

  await expect(page.getByRole("list", { name: "Official papers" }).getByRole("link").first()).toContainText(
    "Found after the day, so when it came out is not known",
  );
  // The House sat past midnight: its last hours come after 23:00, each found later.
  const hours = page.getByRole("list", { name: "Uncorrected debates" }).getByRole("link");
  await expect(hours.nth(-3)).toHaveText(/^23:00–00:00 ↗\s*found later$/);
  await expect(hours.nth(-2)).toHaveText(/^00:00–01:00 ↗\s*found later$/);
  await expect(hours.nth(-1)).toHaveText(/^Full day ↗\s*found later$/);
});
