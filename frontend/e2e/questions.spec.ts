// Run by scripts/browser-test.sh: the stack is loaded from every saved answer of 18 Dec 2026
// and all 545 MPs' lists of Questions of 19 Dec 2026, with the clock stopped at 18 Dec 2026,
// 09:00 IST.
import { expect, test } from "@playwright/test";

const QUESTIONS_PAGE = "https://sansad.in/ls/questions/questions-and-answers";

test("An MP's Questions, a joint Question they asked, its Ministry, and a Minister's and the Speaker's", async ({ page }) => {
  await page.goto("/members/5814-dharmapuri-tamil-nadu");
  const figure = page
    .locator("section.figure")
    .filter({ has: page.getByRole("heading", { level: 2, name: "Questions" }) });
  await expect(figure.locator(".headline")).toContainText("Asked 127 Questions");
  await expect(figure).toContainText("9 starred and 118 unstarred");
  await expect(figure).toContainText("8 of them jointly with other MPs.");
  await expect(figure).toContainText(
    "House average for the same number of Sittings: 118 (8 starred, 110 unstarred), over 485 Members",
  );
  await expect(figure).toContainText(
    "Measured over 136 Sittings: those of their time in the House, 24 Jun 2024 – 3 Dec 2026",
  );
  await expect(figure.getByText("Questions data up to 12 Aug 2026.")).toBeVisible();
  await expect(figure.getByRole("link", { name: /Source: Lok Sabha Secretariat/ })).toHaveAttribute(
    "href",
    QUESTIONS_PAGE,
  );

  // Every Question they are named on, folded until opened; a joint one names the other MP.
  await figure.locator("summary", { hasText: "All 127 Questions they are named on" }).click();
  const joint = figure
    .getByRole("listitem")
    .filter({ hasText: "Implementation of Digital Agriculture Mission in Tamil Nadu" });
  await expect(joint).toContainText("with Navaskani K");
  await joint.getByRole("link", { name: "Implementation of Digital Agriculture Mission in Tamil Nadu" }).click();

  // The Question's page shows its subject and links to the official question and answer.
  await expect(page).toHaveURL(/\/questions\/8-unstarred-2643$/);
  await expect(
    page.getByRole("heading", { level: 1, name: "Implementation of Digital Agriculture Mission in Tamil Nadu" }),
  ).toBeVisible();
  await expect(page.getByText("Unstarred Question 2643 ·")).toBeVisible();
  await expect(page.getByRole("link", { name: "Mani A", exact: true })).toHaveAttribute(
    "href",
    "/members/5814-dharmapuri-tamil-nadu",
  );
  await expect(page.getByRole("link", { name: "Navaskani K", exact: true })).toHaveAttribute(
    "href",
    "/members/4962-ramanathapuram-tamil-nadu",
  );
  await expect(page.getByText("A joint Question: every MP named on it asked it.")).toBeVisible();
  await expect(page.getByRole("link", { name: "English (PDF) ↗" })).toHaveAttribute(
    "href",
    "https://sansad.in/getFile/lsapps/loksabhaquestions/annex/188/AU2643_mM0cVD.pdf?source=lsapps",
  );
  await expect(page.getByRole("link", { name: "Hindi (PDF) ↗" })).toHaveAttribute(
    "href",
    "https://sansad.in/getFile/lsapps/loksabhaquestions/qhindi/188/AU2643_mM0cVD.pdf?source=lsapps",
  );

  // Its Ministry lists the Questions put to it, by Session, the latest first.
  await page.getByRole("link", { name: "Ministry of Agriculture and Farmers Welfare" }).click();
  await expect(page).toHaveURL(/\/ministries\/agriculture-and-farmers-welfare$/);
  await expect(page.locator("[aria-current=page]", { hasText: "Session 8 · 247 Questions" })).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Implementation of Digital Agriculture Mission in Tamil Nadu" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Session 2 · 137 Questions" }).click();
  await expect(page).toHaveURL(/\?session=2$/);
  await expect(page.getByRole("heading", { level: 3, name: "Answered in Session 2" })).toBeVisible();

  // A Minister asks none: not applicable, never zero.
  await page.goto("/members/4268-lucknow-uttar-pradesh");
  await expect(
    page
      .locator("section.figure")
      .filter({ has: page.getByRole("heading", { level: 2, name: "Questions" }) })
      .locator(".headline"),
  ).toHaveText("Not applicable while Cabinet Minister");

  // Nor does the Speaker, who presides.
  await page.goto("/members/4716-kota-rajasthan");
  await expect(
    page
      .locator("section.figure")
      .filter({ has: page.getByRole("heading", { level: 2, name: "Questions" }) })
      .locator(".headline"),
  ).toHaveText("Not applicable while Speaker");

  // An MP who first sat after the latest answer published: no figure yet, and no Office blamed.
  await page.goto("/members/5837-nagaon-assam");
  await expect(
    page
      .locator("section.figure")
      .filter({ has: page.getByRole("heading", { level: 2, name: "Questions" }) })
      .locator(".headline"),
  ).toHaveText("No answers to Questions from their time in the House, 30 Nov – 3 Dec 2026, are published yet.");
});
