// Run by scripts/browser-test.sh: the stack is loaded from the saved sansad.in Member list,
// Council of Ministers, position histories and Office pages of 18 Dec 2026, with the clock
// stopped at 18 Dec 2026, 09:00 IST.
import { expect, test } from "@playwright/test";

test("A citizen finds who answers for a Ministry, and opens a Rajya Sabha Minister's page", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Ministries", exact: true }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Ministries" })).toBeVisible();
  await page.getByRole("link", { name: /^Ministry of Finance/ }).click();

  await expect(page).toHaveURL(/\/ministries\/finance$/);
  await expect(page.getByRole("heading", { level: 1, name: "Ministry of Finance" })).toBeVisible();
  const minister = page.getByRole("listitem").filter({ hasText: "Nirmala Sitharaman" });
  await expect(minister).toContainText("Cabinet Minister");
  await expect(minister).toContainText("Since 9 Jun 2024");
  await expect(page.getByText("Council of Ministers as fetched on 18 Dec 2026, 09:00 IST")).toBeVisible();
  await minister.getByRole("link", { name: "Nirmala Sitharaman" }).click();

  await expect(page).toHaveURL(/\/people\/rs-\d+-nirmala-sitharaman$/);
  await expect(page.getByRole("heading", { level: 1, name: "Nirmala Sitharaman" })).toBeVisible();
  await expect(page.getByText("Minister in the Rajya Sabha")).toBeVisible();
  await expect(page.getByText("Not a Member of the Lok Sabha, so there is no Record of them here.")).toBeVisible();
  const office = page.getByRole("listitem").filter({ hasText: "Cabinet Minister" });
  await expect(office).toContainText("Ministry of Corporate Affairs and Ministry of Finance");
  await expect(office).toContainText("Since 9 Jun 2024");
  await expect(page.getByRole("link", { name: "sansad.in profile ↗" })).toHaveAttribute(
    "href",
    /^https:\/\/sansad\.in\/rs\/members\/biography\/\d+$/,
  );
});

test("A Member's page lists the Offices they hold, with dates and source", async ({ page }) => {
  await page.goto("/members");
  await page.getByLabel("Name of an MP, or of a Constituency").fill("om birla");
  await page.getByRole("button", { name: "Search" }).click();
  await page.getByRole("link", { name: "Om Birla" }).click();

  await expect(page.getByRole("heading", { level: 2, name: "Offices" })).toBeVisible();
  const speaker = page.getByRole("listitem").filter({ hasText: "Speaker" }).first();
  await expect(speaker).toContainText("Since 26 Jun 2024");
  await expect(speaker.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toHaveAttribute(
    "href",
    "https://sansad.in/ls/about/speaker",
  );

  await page.getByRole("link", { name: "All of their Memberships and Offices" }).click();
  await expect(page).toHaveURL(/\/people\/\d+-om-birla$/);
  await expect(page.getByRole("link", { name: "18th Lok Sabha" })).toBeVisible();
});
