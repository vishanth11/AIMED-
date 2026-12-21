import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const root = process.env.TEST_ORIGIN || (process.env.PHASE5_IN_PROCESS === "1"
  ? "http://127.0.0.1:8000" : "http://127.0.0.1:5173");
const output = process.env.AIMED_BROWSER_OUTPUT || "../results_phase5/thermal";
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ channel: "chrome", headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
let bridge;
let callBackend = (resource, method = "GET", body) =>
  page.request.fetch(root + "/aimed-api" + resource, { method, data: body }).then(async response => ({
    status: response.status(), type: response.headers()["content-type"], body: await response.text(),
  }));
if (process.env.PHASE5_IN_PROCESS === "1") {
  bridge = spawn("python", ["tests/phase5_browser_bridge.py"], {
    cwd: "..", env: { ...process.env, PYTHONPATH: "src;." }, stdio: ["pipe", "pipe", "inherit"],
  });
  let id = 0;
  const pending = new Map();
  createInterface({ input: bridge.stdout }).on("line", line => {
    const result = JSON.parse(line);
    pending.get(result.id)?.resolve(result);
    pending.delete(result.id);
  });
  bridge.on("exit", code => pending.forEach(call => call.reject(new Error(`Bridge exited with ${code}`))));
  callBackend = (resource, method = "GET", body) => new Promise((resolve, reject) => {
    pending.set(++id, { resolve, reject });
    bridge.stdin.write(JSON.stringify({ id, resource, method, body }) + "\n");
  });
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.pathname.startsWith("/api/") || ["/openapi.json", "/health"].includes(url.pathname)) {
      const r = await callBackend(url.pathname + url.search, route.request().method(), route.request().postData());
      return route.fulfill({ status: r.status, contentType: r.type, body: r.body,
        headers: { "access-control-allow-origin": "*", "access-control-allow-headers": "*" } });
    }
    if (url.origin !== root) return route.abort();
    const file = url.pathname === "/" ? "/index.html" : url.pathname;
    const ext = file.split(".").at(-1);
    const mime = { html: "text/html", js: "application/javascript", css: "text/css", woff2: "font/woff2" };
    try { return await route.fulfill({ body: await readFile("dist" + file), contentType: mime[ext] }); }
    catch { return route.fulfill({ status: 404 }); }
  });
}

try {
  await page.goto(root + "/#/experimental-design");
  await page.getByRole("heading", { name: "Experimental Design Lab" }).waitFor();
  await page.getByLabel("Operator", { exact: true }).fill("Synthetic browser fixture");
  await page.getByLabel("Device ID").fill("synthetic-sic");
  await page.getByLabel("Dataset ID").fill("baseline");
  await page.getByLabel("Sensor metadata").fill("Synthetic normalized values");
  await page.getByLabel("Calibration reference").fill("Synthetic fixture");
  await page.getByLabel("Measurement file").setInputFiles({
    name: "baseline.csv", mimeType: "text/csv",
    buffer: Buffer.from("time_s,theta,s_recon,y_norm,y_std,s_std\n0,.1,0,.96,.01,0\n1,.2,0,.92,.01,0\n2,.1,0,.96,.01,0\n3,.2,0,.92,.01,0\n4,.1,0,.96,.01,0"),
  });
  await page.getByRole("button", { name: "Create campaign" }).click();
  await page.getByLabel("Candidate grid as JSON").fill('[{"theta":0.1,"s_recon":0.2},{"theta":0.2,"s_recon":-0.2}]');
  await page.getByRole("button", { name: "Rank candidates" }).click();
  await page.getByRole("cell", { name: "candidate-1", exact: true }).waitFor();
  await page.screenshot({ path: output + "/experimental-design-lab.png", fullPage: true });
  const campaign = await page.getByLabel("Campaign").inputValue();
  const history = await callBackend("/api/v1/experimental-design/" + campaign);
  assert.equal(history.status, 200);
  const { data: events } = JSON.parse(history.body);
  const recommendation = events.at(-1).payload;
  await writeFile(output + "/synthetic-recommendation.json", JSON.stringify({ source: "SIMULATED", ...recommendation }, null, 2));
  console.log("PASS synthetic campaign creation and candidate ranking");
  await page.locator('select[name="experiment_id"]').selectOption(recommendation.policy_picks.D);
  await page.getByLabel("Approved procedure reference").fill("SYNTHETIC FIXTURE");
  await page.getByLabel(/I checked the device/).check();
  await page.getByRole("button", { name: "Approve recommendation" }).click();
  await page.getByRole("button", { name: "Await measurement" }).click();
  await page.getByLabel("Dataset ID").fill("followup");
  await page.getByLabel("Sensor metadata").fill("Synthetic normalized values");
  await page.getByLabel("Calibration reference").fill("Synthetic fixture");
  await page.getByLabel("Measurement file").setInputFiles({
    name: "followup.csv", mimeType: "text/csv",
    buffer: Buffer.from("time_s,theta,s_recon,y_norm,y_std,s_std\n0,.1,.2,1.03,.01,0\n1,.1,-.2,.89,.01,0\n2,.2,-.2,.85,.01,0\n3,.2,.2,.99,.01,0\n4,.2,.1,.955,.01,0"),
  });
  await page.getByRole("button", { name: "Upload measurement" }).click();
  await page.getByLabel("Procedure θ tolerance").fill(".11");
  await page.getByLabel("Procedure stress tolerance").fill(".41");
  await page.getByLabel(/Sensor quality and synchronization/).check();
  await page.getByRole("button", { name: "Validate upload" }).click();
  await page.getByRole("button", { name: "Run updated analysis" }).click();
  await page.getByRole("button", { name: "Export before and after report" }).waitFor();
  const analyzed = await callBackend("/api/v1/experimental-design/" + campaign);
  const report = JSON.parse(analyzed.body).data.at(-1).payload;
  assert.equal(report.source, "SIMULATED");
  assert.ok(report.fim_rank_change > 0);
  await writeFile(output + "/synthetic-closed-loop.json", JSON.stringify(report, null, 2));
  console.log("PASS approval, synthetic upload, validation and re-analysis");
} finally {
  await browser.close();
  bridge?.stdin.end();
}
