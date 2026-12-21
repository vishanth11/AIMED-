import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiUrl, download, request } from "./api";

type Archive = {
  simulation_id: string; model_id: string; device_id: string;
  x_coordinates: number[]; y_coordinates: number[]; time_values: number[];
  material_regions: number[][]; region_labels: Record<number, string>;
  geometry_metadata: unknown; boundary_conditions: unknown; solver_metadata: unknown;
  operating_conditions: unknown;
  validation_status: string; source_type: string; power_off_time_s: number | null;
  history: Record<"min" | "max" | "mean" | "hotspot_x" | "hotspot_y", number[]>;
};

const path = "/api/v1/thermal/simulations";
type Point = [number, number];
const palette = [[0, 0, 4], [66, 10, 104], [147, 38, 103], [221, 81, 58], [252, 165, 10], [252, 255, 164]];
const differencePalette = [[37, 99, 235], [245, 245, 245], [220, 38, 38]];

function MapView({ field, low, high, point, hotspot, onHover, onPick, regions, colors = palette }: {
  field: number[][]; low: number; high: number; point?: Point; hotspot?: Point;
  onHover?: (p: Point) => void; onPick?: (p: Point) => void; regions?: number[][];
  colors?: number[][];
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const width = field[0].length, height = field.length, cell = 20;
  useEffect(() => {
    const ctx = canvas.current?.getContext("2d");
    if (!ctx) return;
    field.forEach((row, j) => row.forEach((v, i) => {
      const t = (low === high && colors === differencePalette ? .5
        : Math.max(0, Math.min(1, (v - low) / (high - low || 1)))) * (colors.length - 1);
      const a = colors[Math.floor(t)], b = colors[Math.ceil(t)];
      ctx.fillStyle = Number.isFinite(v) ? `rgb(${a.map((c, k) => Math.round(c + (b[k] - c) * (t % 1))).join(",")})` : "#888";
      ctx.fillRect(i * cell, (height - 1 - j) * cell, cell, cell);
      if (regions) {
        const top = (height - 1 - j) * cell;
        ctx.fillStyle = "#ffffff99";
        if (i && regions[j][i] !== regions[j][i - 1]) ctx.fillRect(i * cell, top, 2, cell);
        if (j && regions[j][i] !== regions[j - 1][i]) ctx.fillRect(i * cell, top + cell - 2, cell, 2);
      }
    }));
    for (const [marker, color] of [[hotspot, "#ff5"], [point, "#fff"]] as const) {
      if (!marker) continue;
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.strokeRect(marker[0] * cell + 2, (height - 1 - marker[1]) * cell + 2, cell - 4, cell - 4);
    }
  }, [field, low, high, point, hotspot, height, regions, colors]);
  function locate(e: React.MouseEvent<HTMLCanvasElement>): Point {
    const r = e.currentTarget.getBoundingClientRect();
    return [Math.min(width - 1, Math.max(0, Math.floor((e.clientX - r.left) / r.width * width))),
      height - 1 - Math.min(height - 1, Math.max(0, Math.floor((e.clientY - r.top) / r.height * height)))];
  }
  return <canvas width={width * cell} height={height * cell} ref={canvas} aria-label="Solver temperature field"
    style={{ display: "block", width: "100%", cursor: onPick ? "crosshair" : undefined }}
    onMouseMove={e => onHover?.(locate(e))} onClick={e => onPick?.(locate(e))} />;
}

function Plot({ data, x, series }: { data: Record<string, number>[]; x: string; series: string[] }) {
  return <ResponsiveContainer width="100%" height={225}>
    <LineChart data={data}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey={x} type="number" domain={["dataMin", "dataMax"]} tickFormatter={n => Number(n).toPrecision(3)} />
      <YAxis domain={["auto", "auto"]} /><Tooltip />
      {series.map((key, i) => <Line key={key} dataKey={key} stroke={["#fb923c", "#60a5fa", "#34d399", "#f472b6"][i % 4]} dot={false} isAnimationActive={false} />)}
    </LineChart>
  </ResponsiveContainer>;
}

export default function ThermalLab() {
  const list = useQuery({ queryKey: ["thermal"], queryFn: ({ signal }) => request<Archive[]>(path, signal) });
  const [id, setId] = useState(""), [compareId, compare] = useState("");
  const [model, selectModel] = useState("FULL"), [cooling, setCooling] = useState(true);
  const [index, setIndex] = useState(0), [playing, play] = useState(false), [speed, setSpeed] = useState(1);
  const [zoom, setZoom] = useState(1), [kelvin, setKelvin] = useState(false), [autoScale, setAuto] = useState(false);
  const [hover, setHover] = useState<Point>(), [point, setPoint] = useState<Point>(), [anchor, setAnchor] = useState<Point>();
  const [section, setSection] = useState("horizontal"), [threshold, setThreshold] = useState(50);
  const [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const viewport = useRef<HTMLDivElement>(null);
  const meta = list.data?.find(r => r.simulation_id === id);
  const other = list.data?.find(r => r.simulation_id === compareId);
  const compatible = !!meta && !!other && meta.device_id === other.device_id &&
    JSON.stringify([meta.geometry_metadata, meta.x_coordinates, meta.y_coordinates, meta.time_values,
      meta.operating_conditions, meta.boundary_conditions, meta.power_off_time_s]) ===
    JSON.stringify([other.geometry_metadata, other.x_coordinates, other.y_coordinates, other.time_values,
      other.operating_conditions, other.boundary_conditions, other.power_off_time_s]);
  const frame = useQuery({ queryKey: ["thermal-frame", id, index], enabled: !!meta,
    queryFn: ({ signal }) => request<number[][]>(`${path}/${id}/frame?index=${index}`, signal), staleTime: Infinity });
  const initial = useQuery({ queryKey: ["thermal-frame", id, 0], enabled: !!meta,
    queryFn: ({ signal }) => request<number[][]>(`${path}/${id}/frame?index=0`, signal), staleTime: Infinity });
  const comparison = useQuery({ queryKey: ["thermal-frame", compareId, index], enabled: compatible,
    queryFn: ({ signal }) => request<number[][]>(`${path}/${compareId}/frame?index=${index}`, signal), staleTime: Infinity });
  const local = useQuery({ queryKey: ["thermal-point", id, point], enabled: !!point && !!meta,
    queryFn: ({ signal }) => request<number[]>(`${path}/${id}/point?x=${point?.[0]}&y=${point?.[1]}`, signal) });
  const last = (meta?.time_values.length ?? 1) - 1;
  useEffect(() => {
    if (!playing || !frame.data) return;
    if (index >= last) { play(false); return; }
    const timer = window.setTimeout(() => setIndex(index + 1), 350 / speed);
    return () => window.clearTimeout(timer);
  }, [playing, index, last, speed, frame.data]);

  function select(id: string) {
    setId(id); setIndex(0); play(false); setPoint(undefined); setHover(undefined); setAnchor(undefined);
  }
  async function launch(form: FormData) {
    setBusy(true); setError("");
    try {
      const inputs = Object.fromEntries([...form.entries()].filter(([, v]) => v !== ""));
      const result = await request<Archive>(path, undefined, { ...inputs, model_id: model, cooling });
      await list.refetch(); select(result.simulation_id);
    } catch (e) { setError(String(e)); } finally { setBusy(false); }
  }

  const toUnit = (k: number) => kelvin ? k : k - 273.15;
  const unit = kelvin ? "K" : "°C";
  const field = frame.data;
  const inspect = hover ?? point;
  const hotspot: Point | undefined = meta && [meta.x_coordinates.indexOf(meta.history.hotspot_x[index]), meta.y_coordinates.indexOf(meta.history.hotspot_y[index])];
  const low = meta ? (autoScale ? meta.history.min[index] : Math.min(...meta.history.min, ...(compatible ? other.history.min : []))) : 0;
  const high = meta ? (autoScale ? meta.history.max[index] : Math.max(...meta.history.max, ...(compatible ? other.history.max : []))) : 0;
  const diff = field && compatible && comparison.data ? field.map((row, y) => row.map((v, x) => v - comparison.data[y][x])) : undefined;
  const abs = diff?.flat().map(Math.abs);
  const maxDiff = abs ? Math.max(...abs) : 0;
  const history = meta?.time_values.map((t, i) => ({ t, min: toUnit(meta.history.min[i]), max: toUnit(meta.history.max[i]), mean: toUnit(meta.history.mean[i]),
    "peak rise (K)": meta.history.max[i] - meta.history.max[0], ...(local.data ? { point: toUnit(local.data[i]) } : {}) })) ?? [];
  let cross: Record<string, number>[] = [];
  let area = 0;
  let gradient: number | undefined;
  if (meta && field) {
    const xs = meta.x_coordinates, ys = meta.y_coordinates;
    const dx = xs[1] - xs[0], dy = ys[1] - ys[0];
    const [px, py] = point ?? hotspot ?? [0, 0];
    const [ax, ay] = anchor ?? [px, py];
    const left = Math.max(0, px - 1), right = Math.min(xs.length - 1, px + 1);
    const bottom = Math.max(0, py - 1), top = Math.min(ys.length - 1, py + 1);
    gradient = Math.hypot((field[py][right] - field[py][left]) / (xs[right] - xs[left]),
      (field[top][px] - field[bottom][px]) / (ys[top] - ys[bottom]));
    const n = Math.max(Math.abs(px - ax), Math.abs(py - ay));
    const positions: Point[] = section === "horizontal" ? xs.map((_, i) => [i, py])
      : section === "vertical" ? ys.map((_, j) => [px, j])
      : Array.from({ length: n + 1 }, (_, k) => [Math.round(ax + (px - ax) * k / (n || 1)), Math.round(ay + (py - ay) * k / (n || 1))]);
    cross = positions.map(([x, y]) => ({
      distance: Math.hypot(xs[x] - xs[positions[0][0]], ys[y] - ys[positions[0][1]]),
      temperature: toUnit(field[y][x]),
    }));
    field.forEach((row, j) => row.forEach((v, i) => {
      if (v - 273.15 > threshold) area += dx * dy * (i === 0 || i === xs.length - 1 ? .5 : 1) * (j === 0 || j === ys.length - 1 ? .5 : 1);
    }));
  }

  return <section className="card" style={{ padding: 20 }}>
    <h2>Thermal Visualization Lab</h2>
    <form onSubmit={e => { e.preventDefault(); void launch(new FormData(e.currentTarget)); }}>
      <label>Device <select><option>4H-SiC planar MOSFET benchmark</option></select></label>{" "}
      <label>Model <select value={model} onChange={e => selectModel(e.target.value)}><option value="FULL">Model A</option><option value="BASELINE">Model B</option></select></label>{" "}
      <label>VDS (V) <input name="vds_V" type="number" step="any" placeholder="Benchmark default" /></label>{" "}
      <label>VGS (V) <input name="vgs_V" type="number" step="any" placeholder="Benchmark default" /></label>{" "}
      <label>Ambient (K) <input name="tamb_K" type="number" step="any" placeholder="Benchmark default" /></label>{" "}
      <label>Duration (µs) <input name="duration_us" type="number" min=".05" max="10" step="any" placeholder="Benchmark default" /></label>{" "}
      <label>Mesh <select name="resolution">{[7, 11, 15].map(n => <option key={n} value={n}>{n} × {n}</option>)}</select></label>{" "}
      <label><input type="checkbox" checked={cooling} onChange={e => setCooling(e.target.checked)} /> Power off halfway</label>{" "}
      <button disabled={busy}>{busy ? "Solving…" : "Run simulation"}</button>
    </form>
    <p role="status">{error || String(list.error ?? frame.error ?? comparison.error ?? local.error ?? "")}</p>
    <label>Saved simulation <select value={id} onChange={e => select(e.target.value)}><option value="">Select a run</option>
      {list.data?.map(r => <option key={r.simulation_id} value={r.simulation_id}>{r.model_id} · {r.simulation_id.slice(0, 8)}</option>)}</select></label>
    {meta && <>
      <p>{meta.device_id} · {meta.model_id} · {meta.source_type} · {meta.validation_status} · {meta.x_coordinates.length} × {meta.y_coordinates.length} nodes</p>
      <div>
        <button onClick={() => play(!playing)}>{playing ? "Pause" : "Play"}</button>{" "}
        <button onClick={() => { play(false); setIndex(0); }}>Restart</button>{" "}
        <button disabled={index === 0} onClick={() => setIndex(index - 1)}>Previous</button>{" "}
        <button disabled={index === last} onClick={() => setIndex(index + 1)}>Next</button>{" "}
        <input aria-label="Time step" type="range" min={0} max={last} value={index} onChange={e => setIndex(+e.target.value)} />{" "}
        <label>Speed <select value={speed} onChange={e => setSpeed(+e.target.value)}>{[.25,.5,1,2,4].map(s => <option key={s} value={s}>{s}×</option>)}</select></label>
        <p>{meta.time_values[index].toExponential(3)} s / {meta.time_values[last].toExponential(3)} s · frame {index} of {last}
          {meta.power_off_time_s !== null && ` · bias removed at ${meta.power_off_time_s.toExponential(3)} s`}</p>
      </div>
      <label>Zoom <input type="range" min="1" max="4" step=".25" value={zoom} onChange={e => setZoom(+e.target.value)} /></label>{" "}
      <label><input type="checkbox" checked={kelvin} onChange={e => setKelvin(e.target.checked)} /> Kelvin</label>{" "}
      <label><input type="checkbox" checked={autoScale} onChange={e => setAuto(e.target.checked)} /> Rescale each frame</label>
      {autoScale && <p>Changing color bounds affects comparisons across frames.</p>}
      <div ref={viewport} style={{ overflow: "auto", maxHeight: 480 }} onMouseLeave={() => setHover(undefined)}>
        <div style={{ width: `${zoom * 100}%` }}>
          {field ? <MapView field={field} low={low} high={high} regions={meta.material_regions} point={point} hotspot={hotspot}
            onHover={setHover} onPick={p => { setAnchor(point); setPoint(p); }} /> : <p>Loading solver frame…</p>}
        </div>
      </div>
      <div style={{ height: 8, background: `linear-gradient(90deg,${palette.map(rgb => `rgb(${rgb.join(",")})`).join(",")})` }} />
      <p>{toUnit(low).toFixed(2)} to {toUnit(high).toFixed(2)} {unit} · x increases right, y increases up · scroll to pan when zoomed</p>
      <p>Min {toUnit(meta.history.min[index]).toFixed(2)} · mean {toUnit(meta.history.mean[index]).toFixed(2)} · max {toUnit(meta.history.max[index]).toFixed(2)} {unit}
        {" · "}Hotspot ({meta.history.hotspot_x[index].toFixed(2)}, {meta.history.hotspot_y[index].toFixed(2)}) µm</p>
      {inspect && field && <p>({meta.x_coordinates[inspect[0]].toFixed(2)}, {meta.y_coordinates[inspect[1]].toFixed(2)}) µm
        {" · "}{toUnit(field[inspect[1]][inspect[0]]).toFixed(3)} {unit} · {meta.region_labels[meta.material_regions[inspect[1]][inspect[0]]]}
        {initial.data && ` · rise ${(field[inspect[1]][inspect[0]] - initial.data[inspect[1]][inspect[0]]).toFixed(3)} K`}</p>}
      <a href={apiUrl(`${path}/${id}/csv?index=${index}`)}>Frame CSV</a>{" · "}
      <a href={apiUrl(`${path}/${id}/npz`)}>Field NPZ</a>{" "}
      <button disabled={!field} onClick={() => {
        const original = viewport.current?.querySelector("canvas");
        if (!original) return;
        const image = document.createElement("canvas");
        image.width = Math.max(700, original.width);
        image.height = original.height + 66;
        const ctx = image.getContext("2d");
        if (!ctx) return;
        ctx.fillStyle = "#111827"; ctx.fillRect(0, 0, image.width, image.height);
        ctx.drawImage(original, 0, 0, image.width, original.height);
        ctx.fillStyle = "white"; ctx.font = "13px sans-serif";
        ctx.fillText(`${id} · ${meta.device_id} · ${meta.model_id}`, 8, original.height + 18);
        ctx.fillText(`${meta.time_values[index].toExponential(4)} s · ${toUnit(low).toFixed(2)} to ${toUnit(high).toFixed(2)} ${unit} · x/y in µm`, 8, original.height + 37);
        ctx.fillText(`${meta.source_type} · ${meta.validation_status}`, 8, original.height + 56);
        const link = document.createElement("a"); link.href = image.toDataURL("image/png");
        link.download = `${id}-${index}.png`; link.click();
      }}>Frame PNG</button>{" "}
      <button onClick={() => download(id, meta)}>Metadata JSON</button>{" "}
      {point && local.data && <button onClick={() => download(`${id}-point`, { ...meta, node: point, temperature_K: local.data })}>Point history JSON</button>}
      <details open><summary>Thermal history ({unit})</summary><Plot data={history} x="t" series={point ? ["min", "mean", "max", "point"] : ["min", "mean", "max"]} />
        <Plot data={history} x="t" series={["peak rise (K)"]} /></details>
      <details><summary>Cross-section at current time</summary>
        <label>Path <select value={section} onChange={e => setSection(e.target.value)}><option>horizontal</option><option>vertical</option><option>line</option></select></label>
        {section === "line" && <p>Click two endpoints to sample the line at nearest mesh nodes.</p>}
        <Plot data={cross} x="distance" series={["temperature"]} />
      </details>
      <details><summary>Hotspot tracking</summary>
        <label>Threshold (°C) <input type="number" value={threshold} onChange={e => setThreshold(+e.target.value)} /></label>
        <p>Estimated area above threshold {area.toFixed(3)} µm² using nodal quadrature.</p>
        {gradient !== undefined && <p>Gradient magnitude at selected node or hotspot {gradient.toPrecision(4)} K/µm.</p>}
        <Plot data={meta.time_values.map((t, i) => ({ t, x: meta.history.hotspot_x[i], y: meta.history.hotspot_y[i] }))} x="t" series={["x", "y"]} />
      </details>
      <details><summary>Model comparison</summary>
        <label>Second run <select value={compareId} onChange={e => compare(e.target.value)}><option value="">Select run</option>
          {list.data?.filter(r => r.simulation_id !== id).map(r => <option key={r.simulation_id} value={r.simulation_id}>{r.model_id} · {r.simulation_id.slice(0, 8)}</option>)}</select></label>
        {other && !compatible && <p>Comparison requires matching mesh, time grid, operating conditions and boundaries.</p>}
        {diff && abs && <><div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 8 }}>
          <MapView field={field!} low={low} high={high} /><MapView field={comparison.data!} low={low} high={high} />
          <MapView field={diff} low={-maxDiff} high={maxDiff} colors={differencePalette} />
        </div><p>{meta.model_id} · {other?.model_id} · signed difference from {(-maxDiff).toPrecision(3)} to {maxDiff.toPrecision(3)} K</p>
        <p>Max absolute difference {maxDiff.toPrecision(4)} K · mean absolute difference {(abs.reduce((a, b) => a + b, 0) / abs.length).toPrecision(4)} K</p></>}
      </details>
      <details><summary>Registered measurement comparison</summary><RegisteredMeasurements key={id} id={id} /></details>
      <details><summary>Solver information and validation</summary><pre>{JSON.stringify({ solver: meta.solver_metadata, boundaries: meta.boundary_conditions, geometry: meta.geometry_metadata }, null, 2)}</pre><p>Spatial uncertainty fields are unavailable for this benchmark.</p></details>
    </>}
  </section>;
}

type MeasurementRevision = {
  id: string;
  data_sha256: string;
  result: {
    source: string;
    aggregate: { n: number; rmse_K: number; bias_K: number };
    rows: { sensor_id: string; time_s: number; x_um: number; y_um: number; measured_K: number;
      solver_interpolated_K: number; measurement_standard_uncertainty_K: number; residual_K: number }[];
  };
};

function RegisteredMeasurements({ id }: { id: string }) {
  const endpoint = `${path}/${id}/measurements`;
  const saved = useQuery({ queryKey: ["registered-thermal-measurements", id],
    queryFn: () => request<MeasurementRevision[]>(endpoint) });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [revisionId, setRevisionId] = useState("");
  const revision = saved.data?.find(row => row.id === revisionId) ?? saved.data?.[0];
  async function upload(form: HTMLFormElement) {
    setError(""); setBusy(true);
    try {
      const input = new FormData(form);
      const manifest = JSON.parse(String(input.get("manifest")));
      const csv = input.get("csv");
      if (!(csv instanceof File)) throw new Error("Choose a point measurement CSV.");
      const row = await request<MeasurementRevision>(endpoint, undefined, { ...manifest, csv: await csv.text() });
      setRevisionId(row.id);
      await saved.refetch();
    } catch (e) { setError(String(e)); }
    finally { setBusy(false); }
  }
  return <>
    <p>Compare a measured device plane at registered coordinates. Use the approved calibration and registration record to prepare the manifest.</p>
    <form onSubmit={event => { event.preventDefault(); void upload(event.currentTarget); }}>
      <label>Point measurement CSV <input type="file" name="csv" accept=".csv,text/csv" required /></label>{" "}
      <label>Thermal registration manifest (JSON) <textarea name="manifest" required rows={4} /></label>{" "}
      <button disabled={busy}>Register and compare</button>
    </form>
    <p role="status">{error || String(saved.error ?? "")}</p>
    {revision && <>
      <label>Measurement revision <select value={revision.id} onChange={event => setRevisionId(event.target.value)}>
        {saved.data?.map(row => <option key={row.id}>{row.id}</option>)}
      </select></label>
      <p>{revision.result.source} · {revision.result.aggregate.n} measured samples · RMSE {revision.result.aggregate.rmse_K.toPrecision(4)} K · bias {revision.result.aggregate.bias_K.toPrecision(4)} K</p>
      <button onClick={() => download(revision.id, revision)}>Export point residuals and provenance</button>
      <table><thead><tr><th>Sensor</th><th>Time (s)</th><th>Position (µm)</th><th>Measured (K)</th>
        <th>Solver interpolation (K)</th><th>Measurement uncertainty (K)</th><th>Residual (K)</th></tr></thead>
        <tbody>{revision.result.rows.slice(0, 30).map((row, index) => <tr key={index}>
          <td>{row.sensor_id}</td><td>{row.time_s.toPrecision(5)}</td>
          <td>{row.x_um.toPrecision(4)}, {row.y_um.toPrecision(4)}</td>
          <td>{row.measured_K.toFixed(3)}</td><td>{row.solver_interpolated_K.toFixed(3)}</td>
          <td>{row.measurement_standard_uncertainty_K.toPrecision(3)}</td><td>{row.residual_K.toFixed(3)}</td>
        </tr>)}</tbody></table>
      {revision.result.rows.length > 30 && <p>Export the revision to access all observations.</p>}
    </>}
  </>;
}
