// Run by scripts/browser-test.sh: the stack is loaded from the saved sansad.in Member
// list and vacant Constituencies of 18 Dec 2026, with the clock stopped at 18 Dec 2026, 09:00 IST.
import { expect, test } from "@playwright/test";

test("A citizen searches for their MP by name and opens the Member page", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Find your MP" }).click();

  // Written without the title and initials sansad.in uses ("Dr.", "D.").
  await page.getByLabel("Name of an MP, or of a Constituency").fill("purandeswari");
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.getByText("1 match for “purandeswari”")).toBeVisible();
  await page.getByRole("link", { name: "D. Purandeswari" }).click();

  await expect(page).toHaveURL(/\/members\/4022-rajahmundry-andhra-pradesh$/);
  await expect(page.getByRole("heading", { level: 1, name: "D. Purandeswari" })).toBeVisible();
  await expect(page.getByText("MP for Rajahmundry, Andhra Pradesh")).toBeVisible();
  await expect(page.getByText("Bharatiya Janata Party (BJP)")).toBeVisible();
  await expect(page.getByText("as of 18 Dec 2026. Recorded daily since 18 Dec 2026.")).toBeVisible();
  await expect(page.getByText("14th, 15th and 18th")).toBeVisible();
  await expect(page.getByRole("link", { name: "sansad.in profile ↗" })).toHaveAttribute(
    "href",
    "https://sansad.in/ls/members/biography/4022?from=members",
  );
  const memberSource = page.locator("p.source").filter({ hasText: "Member list as fetched on 18 Dec 2026, 09:00 IST" });
  await expect(memberSource.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toHaveAttribute(
    "href",
    "https://sansad.in/ls/members/biography/4022?from=members",
  );
});

test("The state list shows each Constituency's MP and marks vacant ones", async ({ page }) => {
  await page.goto("/members");
  await page.getByRole("link", { name: "West Bengal" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "West Bengal" })).toBeVisible();
  await expect(page.getByText("42 Constituencies, 2 vacant")).toBeVisible();
  const basirhat = page.getByRole("listitem").filter({ hasText: "Basirhat" });
  await expect(basirhat).toContainText("Vacant");
  // The only link is to the Constituency's own page: no MP.
  await expect(basirhat.getByRole("link")).toHaveText(["Basirhat"]);
  await expect(basirhat.getByRole("link")).toHaveAttribute("href", "/constituencies/basirhat-west-bengal");
  await expect(page.getByText("Member list as fetched on 18 Dec 2026, 09:00 IST")).toBeVisible();
  await expect(page.getByText("Vacant Constituencies as fetched on 18 Dec 2026, 09:00 IST")).toBeVisible();
});
