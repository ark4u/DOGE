// Run by scripts/browser-test.sh: the stack is loaded from every saved answer of 18 Dec 2026,
// all 157 Sittings' attendance lists included, with the clock stopped at 18 Dec 2026, 09:00 IST.
import { expect, test } from "@playwright/test";

test("A by-election MP's Attendance, the Vacancy before her, and a Sitting's register", async ({ page }) => {
  await page.goto("/members");
  await page.getByLabel("Name of an MP, or of a Constituency").fill("priyanka gandhi");
  await page.getByRole("button", { name: "Search" }).click();
  await page.getByRole("link", { name: "Priyanka Gandhi Vadra" }).click();

  // Measured only over her own time in the House, from her first Sitting after the by-election.
  const figure = page
    .locator("section.figure")
    .filter({ has: page.getByRole("heading", { level: 2, name: "Attendance" }) });
  await expect(figure).toBeVisible();
  await expect(figure).toContainText(/Signed the register on \d+ of 135 Sittings/);
  await expect(figure).toContainText("House average: 85%, over 487 Members");
  await expect(figure).toContainText("Measured over their time in the House, 25 Nov 2024 – 3 Dec 2026");
  await expect(figure.getByText("Attendance data up to the Sitting of 3 Dec 2026.")).toBeVisible();
  await expect(figure.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toHaveAttribute(
    "href",
    "https://sansad.in/ls/members/attendance",
  );

  // Wayanad had no MP from the first Sitting until hers.
  await page.getByRole("link", { name: "Wayanad", exact: true }).click();
  await expect(page).toHaveURL(/\/constituencies\/wayanad-keralam$/);
  await expect(page.getByRole("heading", { level: 1, name: "Wayanad" })).toBeVisible();
  const [vacancy, member] = [
    page.getByRole("listitem").filter({ hasText: "Vacant" }),
    page.getByRole("listitem").filter({ hasText: "Priyanka Gandhi Vadra" }),
  ];
  await expect(vacancy).toContainText(
    "From the Sitting of 24 Jun 2024 until the next MP first sat on 25 Nov 2024: no MP at 22 Sittings.",
  );
  await expect(member).toContainText("25 Nov 2024 – 3 Dec 2026");

  // Basirhat is vacant since the day its MP died, as his position history gives it.
  await page.goto("/constituencies/basirhat-west-bengal");
  await expect(page.getByText("Vacant since 25 Sept 2024: no sitting MP")).toBeVisible();
  const basirhat = page.getByRole("listitem").filter({ hasText: "Vacant" });
  await expect(basirhat).toContainText("Since 25 Sept 2024 (when the seat fell vacant): no MP at 135 Sittings.");
  await expect(basirhat.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toHaveAttribute(
    "href",
    "https://sansad.in/ls/members/biography/4490?from=members",
  );

  // A Minister is not required to sign: not applicable, never zero.
  await page.goto("/members/4268-lucknow-uttar-pradesh");
  await expect(
    page
      .locator("section.figure")
      .filter({ has: page.getByRole("heading", { level: 2, name: "Attendance" }) })
      .locator(".headline"),
  ).toHaveText("Not applicable while Cabinet Minister");

  // The day she first sat, the register lists every Member under their code.
  await page.goto("/sittings/2024-11-25");
  await expect(page.getByRole("heading", { level: 2, name: "Attendance" })).toBeVisible();
  await page.locator("summary", { hasText: "Not required to sign" }).click();
  await expect(page.getByRole("link", { name: "Rajnath Singh" })).toBeVisible();
  await expect(page.getByText(/Attendance list as fetched on/)).toBeVisible();
});
