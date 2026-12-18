// A citizen follows a Bill through both Houses, and finds the Bills a Member and a Sitting
// are part of. Run by scripts/browser-test.sh: the stack is loaded from the Bills lists and
// Bill texts saved on 18 Dec 2026, with the clock stopped at 18 Dec 2026, 09:00 IST.
import { expect, test } from "@playwright/test";

test("A Bill from the Rajya Sabha shows each stage in both Houses with its date and links to its texts", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("navigation").getByRole("link", { name: "Bills" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Bills of the 18th Lok Sabha" })).toBeVisible();
  await page.getByRole("link", { name: /The Boilers Bill, 2024/ }).click();

  await expect(page).toHaveURL(/\/bills\/rs-liv-2024$/);
  await expect(page.getByRole("heading", { level: 1, name: "The Boilers Bill, 2024" })).toBeVisible();
  await expect(page.getByText("Rajya Sabha Bill No. LIV of 2024 · Government Bill")).toBeVisible();
  await expect(page.getByText("Assented · Act 12 of 2025")).toBeVisible();
  await expect(page.getByRole("link", { name: "Ministry of Commerce and Industry" })).toHaveAttribute(
    "href",
    "/ministries/commerce-and-industry",
  );
  // The Members loaded name him Piyush Vedprakash Goyal: no one has the name the Bill
  // prints, and he is the only one with its first and last names.
  await expect(page.getByRole("link", { name: "Piyush Vedprakash Goyal" })).toHaveAttribute(
    "href",
    "/people/5551-piyush-vedprakash-goyal",
  );
  await expect(
    page.getByText("As printed on the Bill as introduced: “Shri Piyush Goyal, Minister of Commerce and Industry”"),
  ).toBeVisible();
  await expect(page.getByText("Bill text read on 18 Dec 2026, 09:00 IST")).toBeVisible();

  const stages = page.getByRole("list").filter({ hasText: "Introduced in the Rajya Sabha" });
  await expect(stages.getByRole("listitem")).toHaveText([
    /Introduced in the Rajya Sabha\s*8 Aug 2024/,
    /Passed by the Rajya Sabha\s*4 Dec 2024/,
    /Passed by the Lok Sabha\s*25 Mar 2025/,
    /Assented to by the President\s*4 Apr 2025/,
  ]);
  await expect(page.getByRole("link", { name: "As introduced ↗" })).toHaveAttribute(
    "href",
    "https://sansad.in/getFile/BillsTexts/RSBillTexts/Asintroduced/Boilers%20bill-E88202482635PM.pdf?source=legislation",
  );
  await expect(page.getByRole("link", { name: /Source: Rajya Sabha Secretariat/ }).last()).toHaveAttribute(
    "href",
    "https://sansad.in/rs/legislation/bills",
  );
  await expect(page.getByText("Bills as fetched on 18 Dec 2026, 09:00 IST")).toBeVisible();
});

test("A Member page lists their Private Member's Bills, and each names them in charge", async ({ page }) => {
  await page.goto("/members/4569-thiruvananthapuram-keralam");

  await expect(page.getByRole("heading", { name: "Private Member's Bills" })).toBeVisible();
  await page
    .getByRole("link", { name: /The High Court of Kerala \(Establishment of a Permanent Bench at Thiruvananthapuram\)/ })
    .click();

  await expect(page).toHaveURL(/\/bills\/ls-27-2024$/);
  await expect(page.getByText("Lok Sabha Bill No. 27 of 2024 · Private Member's Bill")).toBeVisible();
  await expect(page.getByRole("link", { name: "Shashi Tharoor" })).toHaveAttribute(
    "href",
    "/members/4569-thiruvananthapuram-keralam",
  );
  const stages = page.getByRole("list").filter({ hasText: "Introduced in the Lok Sabha" });
  await expect(stages.getByRole("listitem")).toHaveText([
    /Introduced in the Lok Sabha\s*26 Jul 2024/,
    /Passed by the Lok Sabha\s*—/,
    /Passed by the Rajya Sabha\s*—/,
    /Assented to by the President\s*—/,
  ]);
});

test("A Session counts the Bills the Lok Sabha passed, and a Sitting lists the Bills that moved", async ({
  page,
}) => {
  await page.goto("/sessions/8");
  await expect(page.getByRole("heading", { name: "15 Bills passed by the Lok Sabha" })).toBeVisible();

  await page.getByRole("link", { name: "Tue, 1 Dec" }).click();
  await expect(page.getByRole("heading", { name: "Bills that moved" })).toBeVisible();
  const moved = page.getByRole("list").filter({ hasText: "THE DELIMITATION (SECOND) BILL, 2026" });
  await expect(moved.getByRole("listitem")).toHaveCount(3);
  await expect(moved.getByRole("listitem").first()).toContainText("Passed by the Lok Sabha");
});
