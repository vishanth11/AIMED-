import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";

const root = process.env.TEST_ORIGIN || "http://127.0.0.1:5173";
const browser = await chromium.launch({ channel: "chrome", headless: true });
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const errors = [];
page.on("pageerror", error => errors.push(error.message));

try {
  await page.goto(root + "/#/identifiability-lab");
  await page.getByRole("heading", { name: "Equation Discovery & Identifiability Lab" }).waitFor();
  await page.getByLabel("Scenario").selectOption("identifiable");
  await page.getByRole("button", { name: "Run discovery" }).click();
  await page.locator(".p0-metrics").getByText("4/4", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Reveal synthetic reference" }).click();
  await page.getByRole("heading", { name: "Planted synthetic reference" }).waitFor();
  assert.equal(await page.locator(".p0-equation .katex").count(), 2);
  console.log("PASS identifiable run, Fisher rank and KaTeX equation");

  await page.getByLabel("Scenario").selectOption("near");
  await page.getByRole("button", { name: "Run discovery" }).click();
  await page.getByText("INSUFFICIENT_INFORMATION_FOR_STRESS_DISCOVERY", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Compare observation designs" }).click();
  await page.getByRole("heading", { name: "Observation geometry comparison" }).waitFor();
  await page.getByLabel("Scenario").selectOption("confounded");
  await page.getByRole("button", { name: "Run discovery" }).click();
  await page.locator(".p0-metrics").getByText("3/4", { exact: true }).waitFor();
  await page.getByText(/only a₁ \+ 2a₂ is observed/).waitFor();
  await page.getByText("Two indistinguishable coefficient pairs", { exact: true }).click();
  await page.getByText(/Maximum prediction gap on training observations/).waitFor({ state: "visible" });
  console.log("PASS near-confounding warning and exact alias");

  await page.getByRole("button", { name: "Design additional experiment" }).click();
  await page.getByRole("heading", { name: "Before and after additional observations" }).waitFor();
  await page.getByRole("button", { name: "Inspect before intervention" }).click();
  await page.locator(".p0-metrics").getByText("3/4", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Inspect after intervention" }).click();
  await page.getByRole("button", { name: "Reveal synthetic reference" }).click();
  await page.getByRole("button", { name: "Presentation mode" }).click();
  await page.getByRole("button", { name: "Exit presentation" }).waitFor();
  assert.equal(await page.getByRole("heading", { name: "Observation design" }).count(), 0);
  assert.deepEqual(errors, []);
  await mkdir("../results_p0", { recursive: true });
  await page.screenshot({ path: "../results_p0/discovery_demo.png", fullPage: true });
  console.log("PASS D-optimal before/after and presentation mode");
} finally {
  await browser.close();
}
