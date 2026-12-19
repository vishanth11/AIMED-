import { chromium } from "playwright";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";

const browser = await chromium.launch({ channel: "chrome", headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const root = process.env.TEST_ORIGIN || "http://127.0.0.1:5173";
const failures = [];
page.on("pageerror", (error) => failures.push(error.message));
let count = 0;
async function test(name, run) {
  await run();
  console.log("PASS", ++count, name);
}
async function go(path) {
  await page.goto(root + "/#/" + path);
}

try {
  await test("Direct presentation entry and API connection", async () => {
    await go("discovery");
    await page.getByText("API connected").waitFor();
    await page.getByRole("heading", { name: "Recovered equation and planted reference" }).waitFor();
  });

  await test("Reveal exact Phase 1 saved equation", async () => {
    const source = JSON.parse(
      await readFile(resolve(process.cwd(), "..", "data", "phase1_reference_report.json"), "utf8"),
    );
    const expected = source.noise[0].equation.expression;
    await page.getByRole("button", { name: "Reveal discovered equation" }).click();
    await page.getByText(expected, { exact: true }).waitFor();
    await page.getByText(source.noise[0].equation.true_expression, { exact: true }).waitFor();
  });

  await test("Separate Phase 2 and AIMED discovery provenance", async () => {
    await page.getByLabel("Benchmark").selectOption("phase2");
    await page.getByRole("status").getByText(/no standalone recovered-equation record/).waitFor();
    await page.getByLabel("Benchmark").selectOption("aimed");
    const source = JSON.parse(
      await readFile(resolve(process.cwd(), "..", "results_final", "reports", "final_report.json"), "utf8"),
    );
    await page.getByRole("button", { name: "Reveal discovered equation" }).click();
    await page.getByText(source.true_expr, { exact: true }).waitFor();
    await page.getByText(source.stage1_hybrid.pysindy_expr, { exact: true }).waitFor();
    await page.getByText("Noise level · Noise level is not recorded with this saved equation.").waitFor();
  });

  await test("Saved validation and passive/controlled-bending evidence", async () => {
    await go("comparison");
    await page.getByRole("heading", { name: "Held-out validation" }).waitFor();
    await page.getByText("Level 2 · independent solver unseen NRMSE").waitFor();
    await go("reliability");
    await page.getByText("Passive vs controlled bending").waitFor();
    await page.getByRole("button", { name: "Controlled bending" }).click();
    await page.getByText("stress", { exact: true }).waitFor();
    await page.getByRole("button", { name: "Passive conditions" }).click();
    await page.getByText("contact", { exact: true }).waitFor();
  });

  await test("Live solver invocation and saved-run replay", async () => {
    await go("lab");
    const responsePromise = page.waitForResponse(
      (response) =>
        response.url().includes("/api/v1/simulation/benchmark") &&
        response.request().method() === "POST",
      { timeout: 120000 },
    );
    await page.getByRole("button", { name: "Run simulation" }).click();
    const response = await responsePromise;
    assert.equal(response.status(), 200);
    const result = await response.json();
    assert.equal(result.data.mode, "FULL");
    assert.deepEqual(result.data.condition_units, ["V", "V", "K", "MPa"]);
    await page.getByRole("heading", { name: "Simulation fields" }).waitFor();
    await go("experiments");
    await page.getByRole("heading", { name: "Replay a saved solver run" }).waitFor();
    await page.getByLabel("Saved run").waitFor();
    await page.getByText(`AIMED synthetic SiC MOSFET benchmark · FULL · ${result.data.id}`, { exact: true }).waitFor();
    await page.locator("section").filter({ hasText: "LOCAL RUN ARCHIVE" }).getByLabel("Solver field").selectOption({ label: "Hydrostatic stress" });
  });

  await test("Existing design editor remains available", async () => {
    await go("add");
    await page.getByLabel("Design name").fill("Presentation check");
    await page.getByText("Create draft").click();
    const designName = page.getByLabel("Design name");
    await designName.waitFor();
    assert.equal(await designName.inputValue(), "Presentation check");
    await page.locator("svg.editor").waitFor();
  });

  await test("Device library renders distinct chip structures", async () => {
    await go("library");
    await page.locator(".catalog-grid .catalog").first().waitFor();
    const svgs = await page.locator(".catalog-grid .catalog svg.device").evaluateAll((els) =>
      els.slice(0, 12).map((el) => el.querySelectorAll("polygon").length + ":" + el.getAttribute("aria-label")),
    );
    assert.ok(new Set(svgs).size >= 6, `Expected distinct chip SVGs, got: ${svgs.join(", ")}`);
    await go("device?id=finfet");
    await page.getByRole("heading", { name: "FinFET", exact: false }).first().waitFor();
    await page.getByRole("button", { name: "Fin channel" }).last().click();
    await page.getByRole("heading", { name: "Fin channel" }).waitFor();
  });

  await test("Gemini reasoning overlay explains what and why", async () => {
    await page.getByRole("button", { name: "Open Gemini reasoning assistant" }).click();
    await page.getByRole("dialog", { name: "Gemini reasoning overlay" }).waitFor();
    await page.getByRole("button", { name: /Analyze view/i }).click();
    await page.getByText("WHAT IS HAPPENING", { exact: true }).waitFor({ timeout: 15000 });
    await page.getByText("WHY IT IS HAPPENING", { exact: true }).waitFor({ timeout: 15000 });
    await page.getByRole("button", { name: /Show thinking/i }).click();
  });

  assert.deepEqual(failures, []);
  console.log(count + " passed");
} finally {
  await browser.close();
}
