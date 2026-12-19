import { useEffect, useRef, useState } from "react";
import { Minus, Plus, Maximize, Layers3, Play, Download, Cpu } from "lucide-react";
import { Device, getDeviceLayers, getDeviceSpec, type BlueprintData } from "./Device";
import { request, download, useDeviceDetail, useSchema } from "./api";
import type { Run } from "./contracts";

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
      <p>Range {lo.toPrecision(4)} to {hi.toPrecision(4)} · {run.units}</p>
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
    [err, X] = useState("");
  const ctrl = useRef<AbortController | null>(null);
  useEffect(() => () => ctrl.current?.abort(), []);
  useEffect(() => {
    onContextUpdate?.(cfg, run);
  }, [cfg, run]);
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
        <section className="panel inset">
          <small>SAVED LIVE AIMED RUN · SYNTHETIC · {run.run.id}</small>
          <h3>Simulation fields</h3>
          <p>
            {JSON.stringify(cfg) !== JSON.stringify(run.config)
              ? "Parameters changed since this run."
              : "Inputs match this run."}
          </p>
          <Field run={run.run} />
          <button onClick={() => download(run.run.id, run)}>
            <Download />
            Export run
          </button>
        </section>
      )}
    </>
  );
}
