import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import katex from "katex";
import "katex/dist/katex.min.css";
import { request, download } from "./api";
import { Field } from "./Lab";
import type {
  Discovery,
  Validation,
  Intervention,
  Diagnostics,
  Run,
} from "./contracts";
function Plot({ series }: { series: number[][] }) {
  const vals = series.flat(),
    a = Math.min(...vals),
    b = Math.max(...vals);
  return (
    <svg
      className="plot"
      viewBox="0 0 640 150"
      role="img"
      aria-label={"Response traces, range " + a + " to " + b}
    >
      {[20, 55, 90, 125].map((y) => (
        <path key={y} d={"M0 " + y + "h640"} stroke="#323b46" />
      ))}
      {series.map((s, i) => (
        <polyline
          key={i}
          fill="none"
          stroke={["#62d7dc", "#bda1ff", "#e7b771"][i % 3]}
          strokeWidth="2"
          points={s
            .map(
              (v, j) =>
                (j * 620) / (s.length - 1 || 1) +
                10 +
                "," +
                (135 - (120 * (v - a)) / (b - a || 1)),
            )
            .join(" ")}
        />
      ))}
    </svg>
  );
}
export default function Research({ page }: { page: string }) {
  const [level, L] = useState(0),
    [enabled, E] = useState(import.meta.env.VITE_AIMED_DEMO_MODE === "true");
  const [caseId, I] = useState(0);
  const data = useQuery({
    queryKey: ["benchmark", page, level, caseId],
    enabled,
    queryFn: async ({ signal }) => {
      const get = <T,>(path: string) => request<T>(path, signal);
      if (page === "discovery") {
        const { id, candidates } = await get<Discovery>(
          "/api/discovery/" + level,
        );
        return { id, candidates };
      }
      if (page === "comparison")
        return {
          validation: await get<Validation>("/api/validation/" + level),
        };
      if (page === "reliability") {
        const [evidence, diagnostics] = await Promise.all([
          get<Intervention>("/api/intervention/0"),
          get<Diagnostics>("/api/diagnostics"),
        ]);
        return { evidence, diagnostics };
      }
      return { replay: await get<Run>("/api/passive/" + caseId) };
    },
  });
  const scenarios = useQuery({
    queryKey: ["scenarios"],
    enabled: enabled && page === "experiments",
    queryFn: ({ signal }) => request<number[][]>("/api/scenarios", signal),
  });
  const d = data.data;
  return (
    <section className="panel inset">
      <small>COUPLINGLAB RESEARCH ARCHIVE</small>
      <h3>Synthetic benchmark evidence</h3>
      <p>
        Inspect precomputed solver and discovery outputs from the connected
        research API.
      </p>
      {!enabled ? (
        <button className="primary" onClick={() => E(true)}>
          Load synthetic benchmark
        </button>
      ) : (
        <>
          <span className="tag">SYNTHETIC DEMONSTRATION DATA</span>
          {["comparison", "discovery"].includes(page) && (
            <label>
              Noise case
              <select value={level} onChange={(e) => L(+e.target.value)}>
                {[0, 1, 2].map((i) => (
                  <option key={i}>{i}</option>
                ))}
              </select>
            </label>
          )}
          {page === "experiments" && scenarios.data && (
            <label>
              Passive condition
              <select value={caseId} onChange={(e) => I(+e.target.value)}>
                {scenarios.data.map((_, i) => (
                  <option key={i}>{i}</option>
                ))}
              </select>
            </label>
          )}
          {data.isLoading && <p>Loading benchmark…</p>}
          {data.error && (
            <p role="alert">
              {data.error.message}{" "}
              <button onClick={() => data.refetch()}>Retry</button>
            </p>
          )}
          {d?.candidates?.map((c) => (
            <article className="result" key={c.name}>
              <small>{d.id} / RECOVERED LAW</small>
              <h3>{c.name}</h3>
              <div
                className="math"
                dangerouslySetInnerHTML={{
                  __html: katex.renderToString(c.latex, {
                    throwOnError: false,
                  }),
                }}
              />
              <p>Normalized RMSE · {c.error.toPrecision(4)}</p>
              <table>
                <thead>
                  <tr>
                    <th>Term</th>
                    <th>Relative coefficient error</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(c.coefficientErrors).map(([term, v]) => (
                    <tr key={term}>
                      <td>{term}</td>
                      <td>{v?.toPrecision(4) ?? "Unavailable"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p>Recovered terms · {c.recovered.join(", ") || "None"}</p>
              <p>Missing terms · {c.missing.join(", ") || "None"}</p>
            </article>
          ))}
          {d?.validation && (
            <>
              <h3>Held-out prediction error</h3>
              <p>{d.validation.id} · normalized RMSE</p>
              <table>
                <tbody>
                  {["Baseline", "Recovered"].map((v, i) => (
                    <tr key={v}>
                      <th>{v}</th>
                      <td>{d.validation.errors[i].toPrecision(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h3>Held-out response · condition {d.validation.ids[0]}</h3>
              <Plot
                series={[
                  d.validation.baseline,
                  d.validation.recovered,
                  d.validation.truth,
                ].map((s) => s[0].map((r) => r[0]))}
              />
              <p>
                Cyan · baseline　 Violet · recovered　 Amber · synthetic
                reference
              </p>
            </>
          )}
          {d?.evidence && (
            <>
              <h3>Profile likelihood intervals</h3>
              <table>
                <tbody>
                  {d.evidence.profiles.map((p) => (
                    <tr key={p.kind}>
                      <th>{p.kind}</th>
                      <td>{p.interval.join(" — ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p>
                Interval narrowing · {(100 * d.evidence.narrowing).toFixed(2)}%
              </p>
              <h3>Physical constraint checks</h3>
              {d.diagnostics.checks.map((c) => (
                <p key={c.name}>
                  {c.name} · {c.accepted_full ? "Accepted" : "Rejected"}
                </p>
              ))}
              <p>
                Structural rank, Fisher matrix and experimental validation are
                unavailable.
              </p>
            </>
          )}
          {d?.replay && (
            <>
              <p>
                {d.replay.dataset} · {d.replay.id}
              </p>
              <Field run={d.replay} />
            </>
          )}
          {d && (
            <button
              onClick={() =>
                download(page + "-synthetic-benchmark", {
                  provenance: "CouplingLab synthetic benchmark",
                  data: d,
                })
              }
            >
              Export evidence
            </button>
          )}
        </>
      )}
    </section>
  );
}
