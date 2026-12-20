import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import katex from "katex";
import "katex/dist/katex.min.css";
import { Minus, Plus, Maximize, Layers3, Play, Download, Cpu } from "lucide-react";
import { Device, getDeviceLayers, getDeviceSpec, type BlueprintData } from "./Device";
import { request, download, useDeviceDetail, useSchema } from "./api";
import type { DiscoveryResult, Run } from "./contracts";

function Equation({ expression, stressSymbol = "\\sigma_{xx}" }: { expression?: string; stressSymbol?: string }) {
  if (!expression) return <span>Not provided by this result.</span>;
  const latex = expression.replace(/\*\*/g, "^").replace(/\*/g, " \\cdot ").replace(/theta/g, "\\theta").replace(/sigma/g, stressSymbol);
  return <div className="lab-equation" dangerouslySetInnerHTML={{ __html: katex.renderToString(`\\frac{\\mu}{\\mu_0} = ${latex}`, { throwOnError: false, output: "html" }) }} />;
}

function range(values: number[]): [number, number] | null {
  const finite = values.filter(Number.isFinite);
  return finite.length ? [Math.min(...finite), Math.max(...finite)] : null;
}

function RegionThermal({ run }: { run: Run }) {
  const [frame, setFrame] = useState(0);
  const [selected, setSelected] = useState(0);
  const map = run.region_map;
  if (!map || !run.x_coords_um?.length || !run.y_coords_um?.length || map.length !== run.fields[0]?.[1]?.length || map[0]?.length !== run.fields[0]?.[1]?.[0]?.length) {
    return <section className="panel inset"><h3>Region-resolved thermal analysis</h3><p role="status">Unavailable for this standalone synthetic run: the solver response has no cell-to-region map. The raw temperature field below is a computational grid, not temperatures assigned to the illustrated device layers.</p></section>;
  }
  const frames = run.fields;
  const index = Math.min(frame, frames.length - 1);
  const field = frames[index][1];
  const all = frames.flatMap((step) => step[1].flat());
  const global = range(all)!;
  const names = ["Non-channel subdomain (drift proxy)", "Channel computational subdomain"];
  const rows = [0, 1].map((id) => {
    const vals = field.flatMap((row, y) => row.filter((_, x) => map[y][x] === id));
    const limits = range(vals);
    return { id, name: names[id], count: vals.length, min: limits?.[0], max: limits?.[1], mean: vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : undefined };
  });
  const color = (v: number) => {
    const t = Math.max(0, Math.min(1, (v - global[0]) / (global[1] - global[0] || 1)));
    const stops = [[18, 9, 48], [87, 18, 95], [188, 45, 62], [244, 113, 34], [252, 211, 72], [255, 250, 190]];
    const p = t * (stops.length - 1), a = stops[Math.floor(p)], b = stops[Math.min(stops.length - 1, Math.ceil(p))], f = p - Math.floor(p);
    return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * f)).join(",")})`;
  };
  const selectedRow = rows[selected];
  return <section className="panel inset">
    <small>GEOMETRY-AWARE DESIGN BRIDGE · SYNTHETIC · {run.id}</small>
    <h3>Region-resolved thermal analysis</h3>
    <p>Only the channel mask and its non-channel complement are resolved. Drain contact, N+ substrate, P-body, N+ source, gate oxide, gate electrode, and source contact: <b>Not resolved by current solver</b>. The non-channel cells are a drift proxy, not a separately meshed N− drift material layer. Colors use one fixed scale across all frames of this run. Each square is an original numerical cell.</p>
    <label>Solver time · {run.time[index]?.toPrecision(3)} (nondimensional)<input type="range" min="0" max={frames.length - 1} value={index} onChange={(e) => setFrame(+e.target.value)} /></label>
    <div className="region-thermal-grid" style={{ gridTemplateColumns: `repeat(${field[0].length}, 1fr)` }}>
      {field.map((row, y) => row.map((value, x) => <button key={`${y}-${x}`} type="button" className={map[y][x] === selected ? "selected" : ""} style={{ background: color(value) }} title={`${names[map[y][x]]}; θ=${value.toPrecision(5)}; x=${run.x_coords_um![x].toPrecision(4)} µm, y=${run.y_coords_um![y].toPrecision(4)} µm`} aria-label={`${names[map[y][x]]}, temperature rise ${value.toPrecision(4)}`} onClick={() => setSelected(map[y][x])} />))}
    </div>
    <div className="thermal-legend"><span>{global[0].toPrecision(4)}</span><div /><span>{global[1].toPrecision(4)}</span></div>
    <p>Shared color scale: nondimensional temperature rise θ=(T−T₀)/T₀. Hottest resolved subdomain: {rows[0].max! >= rows[1].max! ? rows[0].name : rows[1].name}. Coolest resolved subdomain: {rows[0].min! <= rows[1].min! ? rows[0].name : rows[1].name}.</p>
    <table><thead><tr><th>Resolved subdomain</th><th>Cells</th><th>Min θ</th><th>Mean θ</th><th>Max θ</th></tr></thead><tbody>{rows.map((r) => <tr key={r.id} onClick={() => setSelected(r.id)}><td>{r.name}</td><td>{r.count}</td><td>{r.min?.toPrecision(4)}</td><td>{r.mean?.toPrecision(4)}</td><td>{r.max?.toPrecision(4)}</td></tr>)}</tbody></table>
    <p>Selected: {selectedRow.name} · {selectedRow.count} cells. Physical heat flux, heating rate, and thermal properties of unresolved layers are unavailable from this response.</p>
  </section>;
}

export type LabConfig = {
  vds_V: number;
  vgs_V: number;
  tamb_K: number;
  top_traction_MPa: number;
  side_mode: string;
};

export function Viewer({
  designId = "sic_planar_mosfet",
  onInspect,
}: {
  designId?: string;
  onInspect?: (info: { deviceId: string; deviceName: string; selectedRegion: string; regionDetail: string }) => void;
}) {
  const detailQuery = useDeviceDetail(designId);
  const detail = detailQuery.data;
  const blueprint = detail?.geometry_blueprint as BlueprintData | undefined;
  const spec = getDeviceSpec(designId, blueprint);
  const activeLayers = getDeviceLayers(designId, blueprint);
  const [sel, S] = useState(activeLayers[0]?.name || "N− drift"),
    [zoom, Z] = useState(1),
    [exp, E] = useState(false),
    [hide, H] = useState<string[]>([]),
    [pan, P] = useState([0, 0]);
  const drag = useRef<number[] | null>(null);

  useEffect(() => {
    const first = activeLayers[0]?.name || "";
    if (!activeLayers.some((l) => l.name === sel)) {
      S(first);
    }
  }, [designId, detail?.id]);

  const currentLayer = activeLayers.find((l) => l.name === sel) || activeLayers[0];

  useEffect(() => {
    if (currentLayer) {
      onInspect?.({
        deviceId: designId,
        deviceName: detail?.name || spec.label,
        selectedRegion: currentLayer.name,
        regionDetail: currentLayer.detail,
      });
    }
  }, [designId, detail?.name, spec.label, currentLayer?.name, currentLayer?.detail]);

  return (
    <section className="panel">
      <div className="panelhead">
        <div>
          <small>ARCHITECTURE EXPLORER · {(detail?.category || "device").replace(/_/g, " ").toUpperCase()}</small>
          <h3>{detail?.name || spec.label}</h3>
        </div>
        <span className="tag">{detail?.design_level || "Schematic"}</span>
      </div>
      {detail?.operating_principle && (
        <div className="inset" style={{ paddingTop: 12, paddingBottom: 12, borderBottom: "1px solid #2c353e" }}>
          <p>{detail.operating_principle}</p>
        </div>
      )}
      <div
        className="viewport"
        onPointerDown={(e) => {
          drag.current = [e.clientX, e.clientY, ...pan];
        }}
        onPointerMove={(e) => {
          if (drag.current && e.buttons) {
            const [x, y, a, b] = drag.current;
            P([a + e.clientX - x, b + e.clientY - y]);
          }
        }}
        onPointerUp={() => (drag.current = null)}
      >
        <div
          style={{ transform: "translate(" + pan[0] + "px," + pan[1] + "px)" }}
        >
          <Device
            designId={designId}
            blueprint={blueprint}
            select={S}
            selected={currentLayer?.name || sel}
            explode={exp}
            zoom={zoom}
            hidden={hide}
          />
        </div>
      </div>
      <div className="toolbar">
        <button
          aria-label="Zoom out"
          onClick={() => Z(Math.max(0.5, zoom - 0.2))}
        >
          <Minus />
        </button>
        <button aria-label="Zoom in" onClick={() => Z(Math.min(2, zoom + 0.2))}>
          <Plus />
        </button>
        <button
          aria-label="Fit to view"
          onClick={() => {
            Z(1);
            P([0, 0]);
          }}
        >
          <Maximize />
        </button>
        <button onClick={() => E(!exp)}>
          <Layers3 /> {exp ? "Assemble" : "Explode"} layers
        </button>
        <a className="btn" href="#/library">
          <Cpu /> Switch chip
        </a>
      </div>
      <div className="inset">
        <small>REGION INSPECTOR</small>
        <h3>{currentLayer?.name || sel}</h3>
        <p>
          {currentLayer?.detail || "Structural region"}.{" "}
          {detail?.physics_modules?.length
            ? `Coupled physics: ${detail.physics_modules.join(", ")}.`
            : "Physical dimensions require a calibrated device record."}
        </p>
        <details open>
          <summary>Layers &amp; visibility ({activeLayers.length} regions)</summary>
          {activeLayers.map((l) => (
            <div key={l.name} style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 4 }}>
              <input
                type="checkbox"
                checked={!hide.includes(l.name)}
                aria-label={`Show ${l.name}`}
                onChange={() =>
                  H(
                    hide.includes(l.name)
                      ? hide.filter((x) => x !== l.name)
                      : [...hide, l.name],
                  )
                }
              />
              <button
                type="button"
                className={currentLayer?.name === l.name ? "primary" : ""}
                style={{ padding: "3px 9px", fontSize: 12 }}
                onClick={() => S(l.name)}
              >
                {l.name}
              </button>
            </div>
          ))}
        </details>
      </div>
    </section>
  );
}
export type Entry = {
  config:
    | {
        vds_V: number;
        vgs_V: number;
        tamb_K: number;
        top_traction_MPa: number;
        side_mode: string;
      }
    | {
        bias: number;
        ambient: number;
        bend: number;
        noise: number;
        placement: string;
      };
  run: Run;
  date: string;
  version: 1;
  design: null;
};
export function Field({ run }: { run: Run }) {
  const [frame, F] = useState(0),
    [channel, C] = useState(1);
  const t = Math.min(frame, run.fields.length - 1),
    mat = run.fields[t][channel];
  const vals = mat.flat(),
    lo = Math.min(...vals),
    hi = Math.max(...vals);
  return (
    <div>
      <div className="formrow">
        <label>
          Solver field
          <select value={channel} onChange={(e) => C(+e.target.value)}>
            {["X-directed current density", "Temperature rise", "Hydrostatic stress"].map((v, i) => (
              <option value={i} key={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          Time · {run.time[t].toPrecision(3)} (nondimensional)
          <input
            type="range"
            min="0"
            max={run.fields.length - 1}
            value={t}
            onChange={(e) => F(+e.target.value)}
          />
        </label>
      </div>
      <svg viewBox={"0 0 " + mat[0].length + " " + mat.length} className="heat">
        {mat.map((row, y) =>
          row.map((v, x) => (
            <rect
              key={y + "-" + x}
              x={x}
              y={y}
              width="1.02"
              height="1.02"
              fill={
                "hsl(" + (220 - (185 * (v - lo)) / (hi - lo || 1)) + " 75% 55%)"
              }
            />
          )),
        )}
      </svg>
      <p>
        Range {lo.toPrecision(4)} to {hi.toPrecision(4)} · {run.units}
        {run.x_coords_um?.length && run.y_coords_um?.length
          ? ` · Physical domain x=[0, ${run.x_coords_um[run.x_coords_um.length - 1].toPrecision(3)}] um, y=[0, ${run.y_coords_um[run.y_coords_um.length - 1].toPrecision(3)}] um`
          : ""}
        {run.design_id ? ` · Design ${run.design_id} v${run.design_version ?? 1}` : ""}
        {run.experiment_id ? ` · Experiment ${run.experiment_id}` : ""}
      </p>
      {run.region_map?.length ? (
        <p className="tag">
          Mesh region registration: {run.region_map.flat().filter((v) => v === 1).length} channel cells,{" "}
          {run.region_map.flat().filter((v) => v === 0).length} drift cells ({run.solver_adapter_id || "2D SiC"})
        </p>
      ) : null}
    </div>
  );
}
export function Lab({
  save,
  onContextUpdate,
}: {
  save: (e: Entry) => void;
  onContextUpdate?: (cfg: LabConfig, run: Entry | null) => void;
}) {
  const api = useSchema();
  const [cfg, Q] = useState<LabConfig>({
      vds_V: 8,
      vgs_V: 12,
      tamb_K: 300,
      top_traction_MPa: 0,
      side_mode: "free",
    }),
    [run, R] = useState<Entry | null>(null),
    [busy, B] = useState(false),
    [err, X] = useState(""),
    [designGeom, setDesignGeom] = useState({
      cell_pitch_um: 20,
      drift_thickness_um: 20,
      gate_length_um: 4,
      p_body_depth_um: 2,
      drift_doping_cm3: 1e16,
      model_type: "FULL",
    }),
    [designBusy, setDesignBusy] = useState(false),
    [designErr, setDesignErr] = useState("");
  const ctrl = useRef<AbortController | null>(null);
  const phase1 = useQuery({
    queryKey: ["lab-phase1-saved-equation"],
    queryFn: ({ signal }) => request<DiscoveryResult>("/api/v1/research/discovery/phase1?noise_index=0&method=pysindy", signal),
    enabled: Boolean(run),
  });
  const resultsRef = useRef<HTMLElement | null>(null);
  useEffect(() => () => ctrl.current?.abort(), []);
  useEffect(() => {
    onContextUpdate?.(cfg, run);
  }, [cfg, run]);
  async function executeDesignSimulation() {
    setDesignBusy(true);
    setDesignErr("");
    try {
      for (const [prop, value, unit] of [
        ["electron_mobility", 950.0, "cm^2/(V*s)"],
        ["thermal_conductivity", 370.0, "W/(m*K)"],
        ["permittivity", 9.7, "1"],
      ] as const) {
        await request("/api/v1/materials/sic_4h/properties", undefined, {
          property_id: prop,
          value,
          unit,
          conditions: { temperature_K: 300.0 },
          source: { reference_id: "nsm_sic", locator: "NSM 4H-SiC baseline" },
          review_status: "approved_for_simulation",
        });
      }
      try {
        await request("/api/v1/materials", undefined, { id: "al_metal", name: "Aluminum", family: "metal" });
      } catch {
        /* already exists */
      }
      const cloned = await request<{ design_id: string }>("/api/v1/designs/from-template/sic_planar_mosfet", undefined, {
        name: `Virtual Lab SiC (${designGeom.cell_pitch_um}x${designGeom.drift_thickness_um} um)`,
      });
      const did = cloned.design_id;
      await request(`/api/v1/designs/${did}/geometry/repair-sic`, undefined, {
        physical_width_um: designGeom.cell_pitch_um,
        physical_height_um: designGeom.drift_thickness_um,
      });
      for (const rid of ["n_source", "p_body", "channel", "n_drift", "substrate"]) {
        await request(`/api/v1/designs/${did}/materials/assign`, undefined, { region_id: rid, material_id: "sic_4h" });
      }
      await request(`/api/v1/designs/${did}/materials/assign`, undefined, { region_id: "oxide", material_id: "sio2" });
      for (const rid of ["source", "gate", "drain", "body_contact"]) {
        await request(`/api/v1/designs/${did}/materials/assign`, undefined, { region_id: rid, material_id: "al_metal" });
      }
      const cur = await request<any>(`/api/v1/designs/${did}`);
      cur.geometry.parameters = {
        ...cur.geometry.parameters,
        cell_pitch_um: designGeom.cell_pitch_um,
        drift_thickness_um: designGeom.drift_thickness_um,
        gate_length_um: designGeom.gate_length_um,
        p_body_depth_um: designGeom.p_body_depth_um,
        oxide_thickness_nm: 50.0,
        drift_doping_cm3: designGeom.drift_doping_cm3,
      };
      cur.terminals = (cur.terminals || []).map((t: any) => ({ ...t, boundary_condition: { type: "dirichlet", value_V: 0.0 } }));
      cur.boundary_conditions = { mechanical_side_mode: cfg.side_mode, top_traction_MPa: cfg.top_traction_MPa, biot_heatsink: 0.6 };
      cur.mesh = { strategy: "uniform_2d", status: "generated", nx: 9, ny: 9, steps: 3, picard_iters: 2 };
      await request(`/api/v1/designs/${did}`, undefined, cur, "PUT");
      const sim = await request<any>(`/api/v1/designs/${did}/simulate/run`, undefined, {
        model_type: designGeom.model_type,
        vds_V: cfg.vds_V,
        vgs_V: cfg.vgs_V,
        tamb_K: cfg.tamb_K,
        top_traction_MPa: cfg.top_traction_MPa,
        side_mode: cfg.side_mode,
        compare_with_baseline: true,
      });
      const mappedRun: Run = {
        id: sim.run_id,
        dataset: `UserDeviceDesign ${sim.design_id} (v${sim.design_version})`,
        mode: sim.model_type,
        units: sim.units?.fields || "dimensionless fields with physical um axes",
        condition: [cfg.vds_V, cfg.vgs_V, cfg.tamb_K, cfg.top_traction_MPa],
        condition_units: ["V", "V", "K", "MPa"],
        noise: 0,
        placement: "design geometry grid",
        axis: sim.x_coords_um || [],
        time: sim.time_nd || [],
        fields: sim.fields || [],
        observed: [],
        sensors: [],
        equation: sim.sympy_expr,
        design_id: sim.design_id,
        design_version: sim.design_version,
        experiment_id: sim.experiment_id,
        solver_adapter_id: sim.solver_adapter_id,
        x_coords_um: sim.x_coords_um,
        y_coords_um: sim.y_coords_um,
        region_map: sim.region_map,
        model_a_vs_b_discrepancy: sim.model_a_vs_b_discrepancy,
        solver: { profile: "design_bridge", runtime_s: sim.runtime_s, diagnostics: sim.diagnostics, boundary_residuals: sim.boundary_residuals },
      };
      const entry: Entry = { config: { ...cfg }, run: mappedRun, date: new Date().toISOString(), version: 1, design: null };
      R(entry);
      save(entry);
    } catch (e) {
      setDesignErr(String(e));
    } finally {
      setDesignBusy(false);
    }
  }
  async function execute() {
    if (ctrl.current) return;
    ctrl.current = new AbortController();
    B(true);
    X("");
    try {
      const result = await request<Run>("/api/v1/simulation/benchmark", ctrl.current.signal, cfg);
      if (!result.id || !result.fields?.[0]?.[1]?.length)
        throw Error("Incompatible solver output");
      const entry: Entry = {
        config: { ...cfg },
        run: result,
        date: new Date().toISOString(),
        version: 1,
        design: null,
      };
      R(entry);
      save(entry);
      requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } catch (e) {
      X(String(e));
    } finally {
      B(false);
      ctrl.current = null;
    }
  }
  return (
    <>
      <div className="labgrid">
        <Viewer />
        <section className="panel inset">
            <small>SYNTHETIC AIMED BENCHMARK · MODEL A</small>
            <h3>SiC MOSFET solver</h3>
          <p>
              Standalone synthetic 2D solver run; not tied to an unvalidated device
              design. Inputs use physical units and the solver reports normalized fields.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              execute();
            }}
          >
            {(["vds_V", "vgs_V", "tamb_K", "top_traction_MPa"] as const).map((k) => (
              <label key={k}>
                {{
                  vds_V: "Drain bias (V)",
                  vgs_V: "Gate bias (V)",
                  tamb_K: "Ambient temperature (K)",
                  top_traction_MPa: "Top traction (MPa)",
                }[k]}
                <input
                  type="number"
                  step="any"
                  required
                  min={{ vds_V: 0, vgs_V: 0, tamb_K: 250, top_traction_MPa: 0 }[k]}
                  max={{ vds_V: 24, vgs_V: 24, tamb_K: 600, top_traction_MPa: 100 }[k]}
                  value={cfg[k]}
                  onChange={(e) =>
                    Q({
                      ...cfg,
                      [k]: Number(e.target.value),
                    })
                  }
                />
              </label>
            ))}
            <label>
              Mechanical boundary condition
              <select
                value={cfg.side_mode}
                onChange={(e) => Q({ ...cfg, side_mode: e.target.value })}
              >
                <option value="free">Free sides</option>
                <option value="clamped">Clamped sides</option>
              </select>
            </label>
            <button
              className="primary"
              disabled={busy || !api.data?.paths["/api/v1/simulation/benchmark"]}
            >
              <Play />
              {busy ? "Running solver…" : "Run simulation"}
            </button>
          </form>
          {err && <p role="alert">{err}</p>}
        </section>
      </div>
      {run && (
        <section ref={resultsRef} className="panel inset">
          <small>COMPLETED LIVE SOLVER RUN · SYNTHETIC · {run.run.id}</small>
          <h2>Coupling Equation &amp; Scientific Results</h2>
          <p>
            {JSON.stringify(cfg) !== JSON.stringify(run.config)
              ? "Parameters changed since this run."
              : "Inputs match this run."}
          </p>
          <div className="lab-results-grid">
            <article className="result">
              <small>PREVIOUSLY RECOVERED EQUATION · SAVED PHASE 1 RESEARCH RESULT</small>
              {phase1.data?.available ? <Equation expression={phase1.data.recovered_equation} /> : <p>{phase1.isLoading ? "Loading saved research equation…" : "Saved equation unavailable."}</p>}
              {phase1.data?.available && <p>{phase1.data.method} · noise {(100 * (phase1.data.noise_level ?? 0)).toPrecision(2)}% · {phase1.data.validation_metric_name} {phase1.data.validation_metric?.toPrecision(4)} · source <code>{phase1.data.source_file}</code></p>}
            </article>
            <article className="result">
              <small>PLANTED PHASE 1 REFERENCE</small>
              <Equation expression={phase1.data?.planted_equation} />
              <p>The saved recovered law approximates this planted synthetic benchmark.</p>
            </article>
            <article className="result">
              <small>EQUATION USED BY THIS LIVE {run.run.mode} SIMULATION</small>
              <Equation expression={run.run.equation} stressSymbol="s" />
              <p>The live solver uses this response's model hypothesis. Running the solver does not retrain the neural closure or perform symbolic discovery.</p>
            </article>
          </div>
          <p>Here μ/μ₀ is normalized electron mobility; μ₀ is reference mobility. θ is normalized temperature rise. The saved Phase 1 σₓₓ is normalized axial stress; the live solver's s is normalized hydrostatic stress. Their coefficients describe temperature and stress coupling. The live Model A also contains a θ·s interaction. These synthetic coefficients are not measured SiC material constants.</p>
          <h3>Current simulation summary</h3>
          <div className="lab-summary-grid">
            {(() => {
              const temperature = range(run.run.fields.flatMap((step) => step[1].flat()));
              const stress = range(run.run.fields.flatMap((step) => step[2].flat()));
              const mobility = run.run.mobility ? range(run.run.mobility.flat(2)) : null;
              return <>
                <article className="result"><small>TEMPERATURE RISE θ · NONDIMENSIONAL</small><b>{temperature ? `${temperature[0].toPrecision(4)} to ${temperature[1].toPrecision(4)}` : "Unavailable"}</b></article>
                <article className="result"><small>HYDROSTATIC STRESS s · NONDIMENSIONAL</small><b>{stress ? `${stress[0].toPrecision(4)} to ${stress[1].toPrecision(4)}` : "Unavailable"}</b></article>
                <article className="result"><small>MOBILITY MULTIPLIER</small><b>{mobility ? `${mobility[0].toPrecision(4)} to ${mobility[1].toPrecision(4)}` : "Not returned"}</b></article>
                <article className="result"><small>SOLVER STATUS · {run.run.mode}</small><b>{run.run.solver?.diagnostics?.converged === true ? "Converged" : run.run.solver?.diagnostics?.converged === false ? "Not converged" : "Not reported"}</b></article>
              </>;
            })()}
          </div>
          <p>Submitted parameters: {JSON.stringify(run.config)}</p>
          <RegionThermal key={run.run.id} run={run.run} />
          <h3>Simulation fields</h3>
          <Field run={run.run} />
          <button onClick={() => download(run.run.id, run)}>
            <Download />
            Export run
          </button>
        </section>
      )}
      <section className="panel inset">
        <small>BACKEND DESIGN BRIDGE · 4H-SIC PLANAR MOSFET</small>
        <h3>Parametric Device-to-Solver Run (Model A vs Model B)</h3>
        <p>Translates explicit physical device geometry, doping, and material properties through build_simulation_config into SiCMOSFETSimulator.</p>
        <div className="formrow">
          <label>Cell pitch (µm)<input type="number" step="1" min="5" max="100" value={designGeom.cell_pitch_um} onChange={(e) => setDesignGeom({ ...designGeom, cell_pitch_um: Number(e.target.value) })} /></label>
          <label>Drift thickness (µm)<input type="number" step="1" min="5" max="100" value={designGeom.drift_thickness_um} onChange={(e) => setDesignGeom({ ...designGeom, drift_thickness_um: Number(e.target.value) })} /></label>
          <label>Gate length (µm)<input type="number" step="0.5" min="0.5" max="50" value={designGeom.gate_length_um} onChange={(e) => setDesignGeom({ ...designGeom, gate_length_um: Number(e.target.value) })} /></label>
          <label>P-body depth (µm)<input type="number" step="0.5" min="0.5" max="20" value={designGeom.p_body_depth_um} onChange={(e) => setDesignGeom({ ...designGeom, p_body_depth_um: Number(e.target.value) })} /></label>
          <label>Drift doping (cm^-3)<input type="number" step="1e15" min="1e14" max="1e18" value={designGeom.drift_doping_cm3} onChange={(e) => setDesignGeom({ ...designGeom, drift_doping_cm3: Number(e.target.value) })} /></label>
          <label>Model hypothesis
            <select value={designGeom.model_type} onChange={(e) => setDesignGeom({ ...designGeom, model_type: e.target.value })}>
              <option value="FULL">Model A · FULL</option>
              <option value="BASELINE">Model B · BASELINE</option>
              <option value="NO_INTERACTION">Model B3 · NO_INTERACTION</option>
            </select>
          </label>
        </div>
        <button className="btn" type="button" disabled={designBusy || !api.data?.paths["/api/v1/designs/{design_id}/simulate/run"]} onClick={executeDesignSimulation}>
          <Play /> {designBusy ? "Building & solving device…" : "Run SiC Design (Model A vs B)"}
        </button>
        {designErr && <p role="alert">{designErr}</p>}
      </section>
    </>
  );
}
