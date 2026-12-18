// Run by scripts/browser-test.sh: the stack is loaded from the saved sansad.in calendar
// of 18 Dec 2026, and the clock is stopped at 18 Dec 2026, 09:00 IST.
import { expect, test } from "@playwright/test";

test("Today names the next Sitting day, credits its source and offers to report an error", async ({
  page,
  baseURL,
}) => {
  await page.goto("/");

  await expect(page.getByText("Is the Lok Sabha sitting today?")).toBeVisible();
  await expect(page.getByText("No, today is not a Sitting day.")).toBeVisible();
  await expect(page.getByText("Monday, 21 December 2026")).toBeVisible();
  await expect(page.getByText("Session 9", { exact: true })).toBeVisible();

  await expect(page.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toHaveAttribute(
    "href",
    "https://sansad.in/api_ls/business/AllLoksabhaAndSessionDates",
  );
  await expect(page.getByText("Calendar as fetched on 18 Dec 2026, 09:00 IST")).toBeVisible();

  const report = new URL((await page.getByRole("link", { name: "Report an error" }).getAttribute("href")) ?? "");
  expect(`${report.origin}${report.pathname}`).toBe("https://github.com/ark4u/DOGE/issues/new");
  expect(report.searchParams.get("body")).toContain(`Page: ${baseURL}/`);
});
