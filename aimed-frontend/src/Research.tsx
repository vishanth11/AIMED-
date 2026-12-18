import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { request, download } from "./api";
import { Field } from "./Lab";
import type { DiscoveryResult, ResearchEvidence } from "./contracts";
import type { Entry } from "./Lab";
export default function Research({ page, runs = [] }: { page: string; runs?: Entry[] }) {
  const [benchmark, B] = useState("phase1");
  const [noiseIndex, N] = useState(0);
  const [method, M] = useState("pysindy");
  const [revealed, V] = useState(false);
  const [comparisonMode, C] = useState("intervention");
  const [selectedRunId, S] = useState(runs[0]?.run.id || "");
  const discovery = useQuery({
    queryKey: ["saved-discovery", benchmark, noiseIndex, method],
    enabled: page === "discovery",
    queryFn: ({ signal }) => request<DiscoveryResult>(
      `/api/v1/research/discovery/${benchmark}?noise_index=${noiseIndex}&method=${method}`,
      signal,
    ),
  });
  const evidence = useQuery({
    queryKey: ["saved-research-evidence"],
    enabled: page === "comparison" || page === "reliability",
    queryFn: ({ signal }) => request<ResearchEvidence>("/api/v1/research/evidence", signal),
  });
  const d = discovery.data;
  const savedRun = runs.find((entry) => entry.run.id === selectedRunId) || runs[0];
  return (
    <section className="panel inset">
      {page === "discovery" && (
        <>
          <small>SAVED EQUATION DISCOVERY · SYNTHETIC BENCHMARKS</small>
          <h3>Recovered equation and planted reference</h3>
          <p>Results are read from their original report files; benchmark sources are not mixed.</p>
          <div className="formrow">
            <label>Benchmark
              <select value={benchmark} onChange={(event) => { B(event.target.value); V(false); }}>
                <option value="phase1">Phase 1 · original benchmark</option>
                <option value="phase2">Phase 2 · identifiability benchmark</option>
                <option value="aimed">AIMED · newer pipeline</option>
              </select>
            </label>
            {benchmark !== "phase2" && <>
              {benchmark === "phase1" && <label>Noise level
                <select value={noiseIndex} onChange={(event) => { N(+event.target.value); V(false); }}>
                  <option value={0}>0.1%</option><option value={1}>1%</option><option value={2}>5%</option>
                </select>
              </label>}
              <label>Method
                <select value={method} onChange={(event) => { M(event.target.value); V(false); }}>
                  <option value="pysindy">PySINDy</option><option value="pysr">PySR</option>
                </select>
              </label>
            </>}
          </div>
          {discovery.isLoading && <p>Loading saved equation result…</p>}
          {discovery.error && <p role="alert">Saved result unavailable: {discovery.error.message}</p>}
          {d && <>
            <span className="tag">{d.benchmark}</span>
            <p>Source file · <code>{d.source_file}</code></p>
            {d.available ? <>
              <p>Method · {d.method} · Noise level · {d.noise_level == null ? d.noise_level_note || "Not recorded in saved result" : `${(100 * d.noise_level).toPrecision(3)}%`}</p>
              <button className="primary" onClick={() => V(!revealed)}>{revealed ? "Hide discovered equation" : "Reveal discovered equation"}</button>
              {revealed && <div className="formrow">
                <article className="result"><small>PLANTED REFERENCE · FROM SAVED REPORT</small><pre>{d.planted_equation}</pre></article>
                <article className="result"><small>RECOVERED EQUATION · {d.method}</small><pre>{d.recovered_equation}</pre></article>
              </div>}
              {d.validation_metric != null && <p>{d.validation_metric_name} · {d.validation_metric.toPrecision(5)} (dimensionless)</p>}
            </> : <p role="status">{d.unavailable_reason || "This result is not available in the saved source."}</p>}
            <button onClick={() => download("discovery-" + benchmark, d)}>Export saved result</button>
          </>}
        </>
      )}
      {page === "comparison" && <>
        <small>SAVED VALIDATION · SOURCE-LABELED SYNTHETIC RESULTS</small>
        <h3>Held-out validation</h3>
        {evidence.isLoading && <p>Loading saved validation metrics…</p>}
        {evidence.error && <p role="alert">Validation results unavailable: {evidence.error.message}</p>}
        {evidence.data && <>
          <p>{evidence.data.sources.phase1.label} · <code>{evidence.data.sources.phase1.file}</code></p>
          <table><thead><tr><th>Noise</th><th>Training conditions</th><th>Validation normalized RMSE</th></tr></thead><tbody>
            {evidence.data.phase1_validation.map((item) => <tr key={item.noise_level}><td>{(100 * item.noise_level).toPrecision(3)}%</td><td>{item.train_count}</td><td>{item.normalized_rmse.toPrecision(5)} (dimensionless)</td></tr>)}
          </tbody></table>
          <p>{evidence.data.sources.aimed.label} · <code>{evidence.data.sources.aimed.file}</code></p>
          <table><thead><tr><th>Saved evaluation</th><th>Unseen normalized RMSE</th></tr></thead><tbody>
            {evidence.data.aimed_validation.map((item) => <tr key={item.label}><th>{item.label}</th><td>{item.normalized_rmse.toPrecision(5)} (dimensionless)</td></tr>)}
          </tbody></table>
          <p className="tag">SYNTHETIC ONLY · Level 3 real-device validation: {evidence.data.aimed_level3?.real_data_validated ? "available" : "not performed"}</p>
          <p>{evidence.data.phase2_validation_unavailable_reason}</p>
        </>}
      </>}
      {page === "reliability" && <>
        <small>PHASE 2 · SAVED SYNTHETIC INTERVENTION EVIDENCE</small>
        <h3>Passive vs controlled bending</h3>
        {evidence.isLoading && <p>Loading intervention and diagnostic results…</p>}
        {evidence.error && <p role="alert">Evidence unavailable: {evidence.error.message}</p>}
        {evidence.data?.phase2 && <>
          <p><code>{evidence.data.sources.phase2.file}</code></p>
          <div className="actions">
            <button className={comparisonMode === "passive" ? "primary" : "btn"} onClick={() => C("passive")}>Passive conditions</button>
            <button className={comparisonMode === "intervention" ? "primary" : "btn"} onClick={() => C("intervention")}>Controlled bending</button>
          </div>
          <table><thead><tr><th>Model</th><th>η</th><th>Contact slope</th><th>BIC</th><th>Training NRMSE</th><th>Held-out NRMSE</th></tr></thead><tbody>
            {evidence.data.phase2.confounding.filter((item) => item.design === comparisonMode).map((item) => <tr key={item.model}><th>{item.model}</th><td>{item.eta.toPrecision(4)}</td><td>{item.contact_slope.toPrecision(4)}</td><td>{item.bic.toPrecision(5)}</td><td>{item.train_nrmse.toPrecision(5)}</td><td>{item.heldout_nrmse.toPrecision(5)}</td></tr>)}
          </tbody></table>
          <p>η and contact slope are dimensionless coefficients. NRMSE values are dimensionless normalized errors; BIC is unitless. All results are synthetic.</p>
          <h3>Identifiability diagnostics</h3>
          <p>Passive structural rank {evidence.data.phase2.diagnostics.passive_rank} · independently excited rank {evidence.data.phase2.diagnostics.active_rank}</p>
          <p>{evidence.data.phase2.diagnostics.scope}</p>
          <h3>Saved profile intervals</h3>
          <table><tbody>{evidence.data.phase2.profiles.map((profile) => <tr key={profile.observation + profile.parameter}><th>{profile.observation} · {profile.parameter}</th><td>{profile.interval.map((value) => value.toPrecision(5)).join(" — ")}</td><td>estimate {profile.estimate.toPrecision(5)} · noise {(100 * profile.noise_level).toPrecision(3)}%</td></tr>)}</tbody></table>
          <h3>Physical constraint checks</h3>
          {evidence.data.phase2.constraint_checks.map((check) => <p key={check.name}>{check.name} · {check.accepted_full ? "Accepted" : "Rejected"} · NRMSE {check.nrmse.toPrecision(5)}</p>)}
          <h3>Regime-change diagnostics</h3>
          <p>Null false-alarm rate {(100 * evidence.data.phase2.regime.null_false_alarm_rate).toPrecision(3)}% · {evidence.data.phase2.regime.null_test_sequences} null sequences · {evidence.data.phase2.regime.replicates} synthetic replicates</p>
        </>}
      </>}
      {page === "experiments" && <>
        <small>LOCAL RUN ARCHIVE · REPLAY</small>
        <h3>Replay a saved solver run</h3>
        {savedRun ? <>
          <label>Saved run
            <select value={savedRun.run.id} onChange={(event) => S(event.target.value)}>
              {runs.map((entry) => <option key={entry.run.id} value={entry.run.id}>{entry.run.id} · {entry.date}</option>)}
            </select>
          </label>
          <p>{savedRun.run.dataset} · {savedRun.run.mode} · {savedRun.run.id}</p>
          <Field run={savedRun.run} />
          <button onClick={() => download(savedRun.run.id, savedRun)}>Export replay</button>
        </> : <p>No saved runs yet. <a href="#/lab">Run a synthetic simulation</a> to create one.</p>}
      </>}
    </section>
  );
}
