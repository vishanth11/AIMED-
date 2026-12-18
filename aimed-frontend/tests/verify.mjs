import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome", headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const root = process.env.TEST_ORIGIN || "http://127.0.0.1:5173";
const failures = [];
page.on("pageerror", (e) => failures.push(e.message));
let count = 0;
async function test(name, f) {
  await f();
  console.log("PASS", ++count, name);
}
async function go(path) {
  await page.goto(root + "/#/" + path);
}
try {
  await test("Landing and live schema", async () => {
    await go("");
    await page.getByText("API connected").waitFor();
    await page.getByRole("heading", { name: "Research workbench" }).waitFor();
  });
  await test("Guided demonstration", async () => {
    await page.getByText("Start demonstration").click();
    await page.getByText("JUDGE MODE · 1 / 7").waitFor();
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await page.getByRole("button", { name: "Exit demonstration" }).click();
  });
  await test("Region selection and layer visibility", async () => {
    await page
      .getByRole("button", { name: "Gate electrode", exact: true })
      .focus();
    await page.keyboard.press("Enter");
    await page.getByRole("heading", { name: "Gate electrode" }).waitFor();
    await page.getByText("Layer visibility").click();
    await page
      .getByLabel("Drain contact", { exact: true })
      .filter({ visible: true })
      .last()
      .uncheck();
  });
  await test("Live benchmark simulation and dirty configuration", async () => {
    await page.getByLabel("Electrical bias (1)").fill("0.9");
    await page.getByRole("button", { name: "Run simulation" }).click();
    await page
      .getByRole("heading", { name: "Simulation fields" })
      .waitFor({ timeout: 100000 });
    await page.getByLabel("Solver field").selectOption("2");
    await page.getByLabel("Electrical bias (1)").fill("1");
    await page.getByText("Parameters changed since this run.").waitFor();
  });
  await test("Session report and export", async () => {
    await page.locator("nav").getByText("Reports").click();
    await page.getByLabel("Select run").waitFor();
    await Promise.all([
      page.waitForEvent("download"),
      page.getByText("Export JSON report").click(),
    ]);
  });
  await test("Design creation, geometry history and persistence", async () => {
    await go("add");
    await page.getByLabel("Design name").fill("Geometry test");
    await page.getByText("Create draft").click();
    await page.getByText("Add region").click();
    await page.getByLabel("width (drawing units)").fill("28");
    await page.getByRole("button", { name: "Undo" }).click();
    await page.getByRole("button", { name: "Redo" }).click();
    assert.equal(
      await page.getByLabel("width (drawing units)").inputValue(),
      "28",
    );
    await page.getByText("Save schematic").click();
    await page.reload();
    await page.getByRole("button", { name: "New region" }).click();
    assert.equal(
      await page.getByLabel("width (drawing units)").inputValue(),
      "28",
    );
  });
  await test("Persistent archive and reference comparison", async () => {
    await go("reports");
    await page.reload();
    await page.getByLabel("Select run").waitFor();
    await go("lab");
    await page.getByLabel("Electrical bias (1)").fill("1.1");
    await page.getByRole("button", { name: "Run simulation" }).click();
    await page.getByRole("heading", { name: "Simulation fields" }).waitFor({timeout:100000});
    await go("reports");
    await page.getByLabel("Reference run").waitFor();
    assert.equal(await page.getByLabel("Select run").locator("option").count(), 2);
  });
  await test("Architecture browser and immutable schematic", async () => {
    await go("library");
    await page.getByLabel("Search devices").fill("silicon carbide");
    await page.locator(".catalog").click();
    await page.getByRole("heading", {name:"Device cross-section"}).waitFor();
  });
  await test("Solver failure with no output", async () => {
    await go("lab");
    await page.route("**/api/live", route=>route.fulfill({status:503,body:"Unavailable"}));
    await page.getByRole("button",{name:"Run simulation"}).click();
    await page.getByRole("alert").filter({hasText:"503"}).waitFor();
    assert.equal(await page.getByRole("heading",{name:"Simulation fields"}).count(),0);
    await page.unroute("**/api/live");
  });
  for (const [route, heading] of [
    ["discovery", "PySINDy"],
    ["comparison", "Held-out prediction error"],
    ["reliability", "Physical constraint checks"],
    ["experiments", "Synthetic benchmark evidence"],
  ])
    await test(route + " benchmark", async () => {
      await go(route);
      await page.getByText("Load synthetic benchmark").click();
      await page.getByText("Export evidence").waitFor({ timeout: 90000 });
      await page.getByRole("heading", { name: heading, exact: true }).waitFor();
    });
  await test("Disconnected backend", async () => {
    await page.route("**/research-api/**", (r) => r.abort());
    await go("lab");
    await page.reload();
    await page.getByText("API disconnected").waitFor();
    assert(await page.getByText("Run simulation").isDisabled());
  });
  assert.deepEqual(failures, []);
  console.log(count + " passed");
} finally {
  await browser.close();
}
