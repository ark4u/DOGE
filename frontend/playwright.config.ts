// Browser tests run against the full stack (see scripts/browser-test.sh), on a phone-sized screen.
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  reporter: "list",
  use: {
    baseURL: process.env.BASE_URL ?? "http://localhost:3000",
  },
  projects: [{ name: "phone", use: { ...devices["Pixel 7"] } }],
});
