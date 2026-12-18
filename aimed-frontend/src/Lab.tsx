import { useEffect, useRef, useState } from "react";
import { Minus, Plus, Maximize, Layers3, Play, Download } from "lucide-react";
import { Device, layers } from "./Device";
import { request, download, useSchema } from "./api";
import type { Run } from "./contracts";
const details = [
  "Bottom electrical terminal",
  "Heavily doped n-type base",
  "Lightly doped n-type region",
  "P-type body region",
  "Heavily doped n-type source",
  "Insulator beneath the gate",
  "Gate control terminal",
  "Upper electrical terminal",
];
export function Viewer() {
  const [sel, S] = useState("N− drift"),
    [zoom, Z] = useState(1),
    [exp, E] = useState(false),
    [hide, H] = useState<string[]>([]),
    [pan, P] = useState([0, 0]);
  const drag = useRef<number[] | null>(null);
  return (
    <section className="panel">
      <div className="panelhead">
        <h3>Device cross-section</h3>
        <span className="tag">Schematic</span>
      </div>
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
            select={S}
            selected={sel}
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
      </div>
      <div className="inset">
        <small>REGION INSPECTOR</small>
        <h3>{sel}</h3>
        <p>
          {details[layers.indexOf(sel)]}. Physical dimensions require a device
          record.
        </p>
        <details>
          <summary>Layer visibility</summary>
          {layers.map((l) => (
            <label key={l}>
              <input
                type="checkbox"
                checked={!hide.includes(l)}
                onChange={() =>
                  H(
                    hide.includes(l)
                      ? hide.filter((x) => x !== l)
                      : [...hide, l],
                  )
                }
              />{" "}
              {l}
            </label>
          ))}
        </details>
      </div>
    </section>
  );
}
export type Entry = {
  config: {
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
            {["Current density", "Temperature", "Stress"].map((v, i) => (
              <option value={i} key={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          Time · {run.time[t].toPrecision(3)} (1)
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
      </p>
    </div>
  );
}
export function Lab({ save }: { save: (e: Entry) => void }) {
  const api = useSchema();
  const [cfg, Q] = useState({
      bias: 0.85,
      ambient: 0,
      bend: 0,
      noise: 0.01,
      placement: "",
    }),
    [run, R] = useState<Entry | null>(null),
    [busy, B] = useState(false),
    [err, X] = useState("");
  const ctrl = useRef<AbortController | null>(null);
  useEffect(() => () => ctrl.current?.abort(), []);
  async function execute() {
    if (ctrl.current) return;
    ctrl.current = new AbortController();
    B(true);
    X("");
    try {
      const result = await request<Run>("/api/live", ctrl.current.signal, cfg);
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
          <small>OPERATING CONDITIONS</small>
          <h3>CouplingLab solver</h3>
          <p>
            Synthetic 2D benchmark domain. Inputs and fields are nondimensional.
            The MOSFET schematic is independent.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              execute();
            }}
          >
            {(["bias", "ambient", "bend"] as const).map((k, i) => (
              <label key={k}>
                {["Electrical bias", "Ambient offset", "Mechanical bend"][i]}{" "}
                (1)
                <input
                  type="number"
                  step="any"
                  required
                  min={[0.35, -0.12, -1.3][i]}
                  max={[1.35, 0.22, 1.3][i]}
                  value={cfg[k]}
                  onChange={(e) =>
                    Q({
                      ...cfg,
                      [k]: e.target.value === "" ? "" : Number(e.target.value),
                    })
                  }
                />
              </label>
            ))}
            <label>
              Observation noise (1)
              <select
                value={cfg.noise}
                onChange={(e) => Q({ ...cfg, noise: +e.target.value })}
              >
                {[0, 0.001, 0.01, 0.05].map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
            <label>
              Sensor placement
              <select
                value={cfg.placement}
                onChange={(e) => Q({ ...cfg, placement: e.target.value })}
              >
                {["", "spread", "hot", "sink"].map((n) => (
                  <option key={n} value={n}>
                    {n || "Default"}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="primary"
              disabled={busy || !api.data?.paths["/api/live"]}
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
          <small>SYNTHETIC BENCHMARK · {run.run.id}</small>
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
