import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { chromium } from "playwright";

const root = process.env.TEST_ORIGIN || (process.env.PHASE5_IN_PROCESS === "1"
  ? "http://127.0.0.1:8000" : "http://127.0.0.1:5173");
const api = "/aimed-api/api/v1/thermal/simulations";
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
  await page.goto(root + "/#/thermal-lab");
  await page.getByRole("heading", { name: "Thermal Visualization Lab" }).waitFor();
  const result = page.waitForResponse(r => r.url().endsWith(api.replace("/aimed-api", "")) && r.request().method() === "POST");
  await page.getByRole("button", { name: "Run simulation" }).click();
  const response = await result;
  assert.equal(response.status(), 201);
  const { data: meta } = await response.json();
  const slider = page.getByRole("slider", { name: "Time step" });
  await slider.waitFor();
  await page.getByRole("button", { name: "Next" }).click();
  assert.equal(await slider.inputValue(), "1");
  await page.getByRole("button", { name: "Previous" }).click();
  assert.equal(await slider.inputValue(), "0");
  await page.getByRole("button", { name: "Play" }).click();
  await page.waitForFunction(() => +document.querySelector('[aria-label="Time step"]').value > 0);
  await page.getByRole("button", { name: "Pause" }).click();
  await page.getByRole("button", { name: "Restart" }).click();
  assert.equal(await slider.inputValue(), "0");
  await page.getByLabel("Speed").selectOption("4");
  const shotIndex = meta.time_values.indexOf(meta.power_off_time_s);
  await slider.fill(String(shotIndex));
  const canvas = page.getByLabel("Solver temperature field");
  await canvas.waitFor();
  const box = await canvas.boundingBox();
  const x = 1, y = 2;
  await canvas.click({ position: {
    x: (x + .5) * box.width / meta.x_coordinates.length,
    y: (meta.y_coordinates.length - y - .5) * box.height / meta.y_coordinates.length,
  } });
  const frame = await callBackend(api.replace("/aimed-api", "") + "/" + meta.simulation_id + "/frame?index=" + shotIndex);
  const { data: values } = JSON.parse(frame.body);
  const temp = (values[y][x] - 273.15).toFixed(3);
  await page.getByText(new RegExp(temp + " °C")).waitFor();
  await page.getByRole("button", { name: "Point history JSON" }).waitFor();
  const csv = await callBackend(api.replace("/aimed-api", "") + "/" + meta.simulation_id + "/csv?index=" + shotIndex);
  assert.match(csv.body, /temperature_K/);
  await page.screenshot({ path: output + "/thermal-lab.png", fullPage: true });
  console.log("PASS thermal playback, node inspection, history, CSV and screenshot");
  const alternate = await callBackend(api.replace("/aimed-api", ""), "POST", JSON.stringify({ model_id: "BASELINE", cooling: true }));
  assert.equal(alternate.status, 201);
  const alternateId = JSON.parse(alternate.body).data.simulation_id;
  // Reload to discover the independently generated comparison archive.
  await page.reload();
  await page.getByLabel("Saved simulation").selectOption(meta.simulation_id);
  await page.locator("summary").filter({ hasText: /^Model comparison$/ }).click();
  await page.getByLabel("Second run").selectOption(alternateId);
  await page.getByText(/Max absolute difference/).waitFor();
  console.log("PASS registered Model A/B comparison");
  await page.locator("summary").filter({ hasText: /^Registered measurement comparison$/ }).click();
  const duration = meta.time_values.at(-1);
  await page.getByLabel("Thermal registration manifest (JSON)").fill(JSON.stringify({
    dataset_id: "synthetic-browser-thermal", device_id: meta.device_id, source: "SYNTHETIC_FIXTURE",
    campaign_id: "synthetic-browser", specimen_id: "fixture", experiment_id: "registered-thermal",
    operator: "browser-fixture", calibration_ref: "synthetic", condition_ref: "synthetic",
    registration_ref: "identity in micrometres", observable: "REGISTERED_DEVICE_PLANE",
    time_offset_s: 0, xy_to_device_um: [[1, 0, 0], [0, 1, 0]],
  }));
  await page.getByLabel("Point measurement CSV").setInputFiles({
    name: "synthetic-points.csv", mimeType: "text/csv",
    buffer: Buffer.from(`sensor_id,time_s,x,y,temperature_K,standard_uncertainty_K\np,0,0,0,300,0.1\np,${duration},0,0,300,0.1\n`),
  });
  await page.getByRole("button", { name: "Register and compare" }).click();
  await page.getByText(/SYNTHETIC_FIXTURE · 2 measured samples/).waitFor();
  console.log("PASS registered thermal measurement upload and point residuals");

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
