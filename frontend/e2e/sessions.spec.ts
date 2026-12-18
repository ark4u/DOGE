// A citizen looks back through the Sessions, opens one, and opens one of its Sittings.
// The stack is loaded from the calendar saved on 18 Dec 2026, with the clock stopped there.
import { expect, test } from "@playwright/test";

test("Sessions lead to a Session's Sitting periods and Recess, and on to a Sitting", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("navigation").getByRole("link", { name: "Sessions" }).click();

  await expect(page.getByRole("heading", { name: "Sessions of the 18th Lok Sabha" })).toBeVisible();
  const recalled = page.getByRole("link", { name: /^Session 8\b/ });
  await expect(recalled).toContainText("20 Jul – 13 Aug 2026 and 30 Nov – 3 Dec 2026");
  await expect(recalled).toContainText("23 Sittings");
  await expect(page.getByRole("link", { name: /^Session 9\b/ })).toContainText("7 Sitting days scheduled");

  await recalled.click();
  await expect(page.getByRole("heading", { name: "Session 8", level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { name: /Sitting period 2/ })).toContainText("30 Nov – 3 Dec 2026");
  await expect(page.getByText("Recess: 14 Aug – 29 Nov 2026")).toBeVisible();
  await expect(page.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toBeVisible();

  await page.getByRole("link", { name: "Tue, 1 Dec" }).click();
  await expect(page.getByRole("heading", { name: "Tuesday, 1 December 2026" })).toBeVisible();
  await expect(page.getByText("Sitting period 2, 30 Nov – 3 Dec 2026")).toBeVisible();
  await expect(page.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toBeVisible();
});

test("A Sitting day still to come has no Sitting page yet", async ({ page }) => {
  const response = await page.goto("/sittings/2026-12-21");

  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Not found" })).toBeVisible();
});
