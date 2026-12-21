import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { request, download } from "./api";
import { Field } from "./Lab";
import type { DiscoveryResult, ResearchEvidence } from "./contracts";
import type { Entry } from "./Lab";
export default function Research({ page, runs = [] }: { page: string; runs?: Entry[] }) {
  const [benchmark, B] = useState("phase1");
  const [aimedRunId, setAimedRunId] = useState("aimed_standard");
  const [aimedSchedule, setAimedSchedule] = useState("hybrid");
  const [noiseIndex, N] = useState(0);
  const [method, M] = useState("pysindy");
  const [revealed, V] = useState(false);
  const [comparisonMode, C] = useState("intervention");
  const [selectedRunId, S] = useState(runs[0]?.run.id || "");
  const discovery = useQuery({
    queryKey: ["saved-discovery", benchmark, noiseIndex, method, aimedRunId, aimedSchedule],
    enabled: page === "discovery",
    queryFn: ({ signal }) => request<DiscoveryResult>(
      `/api/v1/research/discovery/${benchmark}?noise_index=${noiseIndex}&method=${method}&run_id=${aimedRunId}&schedule=${aimedSchedule}`,
      signal,
    ),
  });
  const evidence = useQuery({
    queryKey: ["saved-research-evidence", aimedRunId],
    enabled: page === "comparison" || page === "reliability",
    queryFn: ({ signal }) => request<ResearchEvidence>(`/api/v1/research/evidence?run_id=${aimedRunId}`, signal),
  });
  const phase3 = useQuery({
    queryKey: ["saved-phase3-evidence"],
    enabled: page === "discovery" || page === "reliability",
    queryFn: ({ signal }) => request<any>("/api/v1/research/phase3", signal),
  });
  const d = discovery.data;
  const savedRun = runs.find((entry) => entry.run.id === selectedRunId) || runs[0];
  return (
    <section className="panel inset">
      {page === "discovery" && (
        <>
          <small>SAVED EQUATION DISCOVERY · SYNTHETIC BENCHMARKS</small>
          <p><a href="#/identifiability-lab">Open the live Equation Discovery &amp; Identifiability Lab</a></p>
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
              {benchmark === "aimed" && <>
                <label>Run profile
                  <select value={aimedRunId} onChange={(event) => { setAimedRunId(event.target.value); V(false); }}>
                    <option value="aimed_standard">Standard (9x9, 3 steps)</option>
                    <option value="aimed_quick">Quick (7x7, 2 steps)</option>
                  </select>
                </label>
                <label>Schedule
                  <select value={aimedSchedule} onChange={(event) => { setAimedSchedule(event.target.value); V(false); }}>
                    <option value="hybrid">hybrid</option>
                    <option value="joint">joint</option>
                    <option value="staged">staged</option>
                  </select>
                </label>
              </>}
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
              <p>Method · {d.method}{d.profile ? ` · Profile · ${d.profile} (${d.grid}, seed=${d.seed}, schedule=${d.schedule})` : ""} · Noise level · {d.noise_level == null ? d.noise_level_note || "Not recorded in saved result" : `${(100 * d.noise_level).toPrecision(3)}%`}</p>
              <button className="primary" onClick={() => V(!revealed)}>{revealed ? "Hide discovered equation" : "Reveal discovered equation"}</button>
              {revealed && <div className="formrow">
                <article className="result"><small>PLANTED REFERENCE · FROM SAVED REPORT</small><pre>{d.planted_equation}</pre></article>
                <article className="result"><small>RECOVERED EQUATION · {d.method}</small><pre>{d.recovered_equation}</pre></article>
              </div>}
              {d.train_nrmse != null && <p>Training normalized RMSE · {d.train_nrmse.toPrecision(5)} (dimensionless)</p>}
              {d.validation_metric != null && <p>{d.validation_metric_name} · {d.validation_metric.toPrecision(5)} (dimensionless)</p>}
            </> : <p role="status">{d.unavailable_reason || "This result is not available in the saved source."}</p>}
            <button onClick={() => download("discovery-" + benchmark, d)}>Export saved result</button>
          </>}
          {phase3.data?.available && phase3.data?.work_package_b_robustness && <>
            <hr />
            <small>PHASE 3 ROBUSTNESS · SOURCE {phase3.data.source_file} ({phase3.data.profile})</small>
            <h3>Noise robustness, sensor sparsity & cross-method stability</h3>
            {phase3.data.work_package_b_robustness.noise_sweep?.length > 0 && (
              <table>
                <thead><tr><th>Noise</th><th>Precision</th><th>Recall</th><th>Train NRMSE</th><th>Held-out NRMSE</th><th>Calibration</th></tr></thead>
                <tbody>
                  {phase3.data.work_package_b_robustness.noise_sweep.map((r: any) => (
                    <tr key={r.noise_level}>
                      <td>{(100 * r.noise_level).toFixed(1)}%</td>
                      <td>{(100 * r.precision_mean).toFixed(0)}%</td>
                      <td>{(100 * r.recall_mean).toFixed(0)}%</td>
                      <td>{r.train_nrmse_mean == null ? "—" : r.train_nrmse_mean.toPrecision(4)}</td>
                      <td>{r.unseen_nrmse_mean == null ? "—" : r.unseen_nrmse_mean.toPrecision(4)}</td>
                      <td>{r.calibration_status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {phase3.data.work_package_b_robustness.sensor_sparsity_and_placement?.length > 0 && (
              <table>
                <thead><tr><th>Sensor Layout</th><th># Sensors</th><th>Recall</th><th>Cond. Number</th><th>Identifiability</th></tr></thead>
                <tbody>
                  {phase3.data.work_package_b_robustness.sensor_sparsity_and_placement.map((s: any) => (
                    <tr key={s.config_label}>
                      <td>{s.config_label}</td>
                      <td>{s.n_sensors}</td>
                      <td>{(100 * s.recall).toFixed(0)}%</td>
                      <td>{Number(s.condition_number).toPrecision(4)}</td>
                      <td>{s.identifiability_status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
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
        {evidence.data?.aimed_reliability && <>
          <hr />
          <small>AIMED RELIABILITY · PROFILE {evidence.data.aimed_reliability.metadata?.profile?.toUpperCase()} ({evidence.data.aimed_reliability.run_id})</small>
          <h3>Identifiability, uncertainty calibration & active OED</h3>
          {evidence.data.aimed_reliability.structural && <p>AIMED ODE structural rank: passive {evidence.data.aimed_reliability.structural.passive_rank}/{evidence.data.aimed_reliability.structural.num_params} · active {evidence.data.aimed_reliability.structural.active_rank}/{evidence.data.aimed_reliability.structural.num_params}</p>}
          {evidence.data.aimed_reliability.uncertainty?.calibration_honesty_note && <p role="status">{evidence.data.aimed_reliability.uncertainty.calibration_honesty_note}</p>}
          {evidence.data.aimed_reliability.uncertainty?.coverage_by_level_quantile && (
            <table>
              <thead><tr><th>Nominal</th><th>Quantile (a1 / a2 / a3)</th><th>Gaussian (a1 / a2 / a3)</th></tr></thead>
              <tbody>
                {(["50", "80", "90", "95"] as const).map((lvl) => {
                  const q = evidence.data!.aimed_reliability!.uncertainty!.coverage_by_level_quantile![lvl] || {};
                  const g = evidence.data!.aimed_reliability!.uncertainty!.coverage_by_level_gaussian?.[lvl] || {};
                  return <tr key={lvl}><th>{lvl}%</th><td>{[q.a1, q.a2, q.a3].map((v) => v == null ? "—" : `${(100 * v).toFixed(1)}%`).join(" / ")}</td><td>{[g.a1, g.a2, g.a3].map((v) => v == null ? "—" : `${(100 * v).toFixed(1)}%`).join(" / ")}</td></tr>;
                })}
              </tbody>
            </table>
          )}
          {evidence.data.aimed_reliability.top_recommended_experiment?.label && (
            <p>Top Active OED Recommendation: <b>{evidence.data.aimed_reliability.top_recommended_experiment.label}</b> (D-opt gain: {evidence.data.aimed_reliability.top_recommended_experiment.d_opt_gain?.toPrecision(4)})</p>
          )}
        </>}
        {phase3.data?.available && phase3.data?.work_package_a_uq && <>
          <hr />
          <small>PHASE 3 CONFORMAL CALIBRATION & ACTIVE OED ({phase3.data.profile} · {phase3.data.work_package_a_uq.n_conformal_realizations} realizations)</small>
          <h3>Split-conformal calibration (ID exchangeable vs. OOD shift)</h3>
          {Object.entries(phase3.data.work_package_a_uq.results_by_noise || {}).slice(0, 1).map(([nl, block]: [string, any]) => (
            <div key={nl}>
              <p>
                Noise {(100 * Number(nl)).toFixed(1)}% · n_cal={block.n_cal_conditions} · Small-cal guard (2 pts): <code>{block.small_cal_guard_status}</code> ·
                ID Status: <b>{block.in_distribution_normalized_conformal?.acceptance?.status}</b> ·
                OOD Status: <b>{block.out_of_distribution_extrapolation?.acceptance?.status}</b>
              </p>
              <table>
                <thead><tr><th>Nominal</th><th>ID Empirical (Wilson 95% CI)</th><th>ID Width</th><th>OOD Empirical</th><th># Obs (ID/OOD)</th></tr></thead>
                <tbody>
                  {(["50", "80", "90", "95"] as const).map((lvl) => {
                    const idL = block.in_distribution_normalized_conformal?.levels?.[lvl];
                    const oodL = block.out_of_distribution_extrapolation?.levels?.[lvl];
                    return (
                      <tr key={lvl}>
                        <th>{lvl}%</th>
                        <td>{idL ? `${(100 * idL.empirical_coverage).toFixed(1)}% [${(100 * idL.wilson_ci_95[0]).toFixed(1)}%, ${(100 * idL.wilson_ci_95[1]).toFixed(1)}%]` : "—"}</td>
                        <td>{idL ? idL.mean_width.toPrecision(4) : "—"}</td>
                        <td>{oodL ? `${(100 * oodL.empirical_coverage).toFixed(1)}%` : "—"}</td>
                        <td>{idL && oodL ? `${idL.n_obs} / ${oodL.n_obs}` : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ))}
          {phase3.data.work_package_d_oed?.top_candidates?.length > 0 && (
            <>
              <h3>Multi-criteria Active OED ranking</h3>
              <table>
                <thead><tr><th>Candidate Experiment</th><th>D-opt Gain</th><th>A-opt Red.</th><th>E-opt Gain</th><th>Target Params</th></tr></thead>
                <tbody>
                  {phase3.data.work_package_d_oed.top_candidates.slice(0, 3).map((c: any) => (
                    <tr key={c.label}>
                      <td>{c.label}</td>
                      <td>{Number(c.d_opt_gain).toPrecision(4)}</td>
                      <td>{Number(c.a_opt_reduction).toPrecision(4)}</td>
                      <td>{Number(c.e_opt_gain).toPrecision(4)}</td>
                      <td>{(c.target_parameters || []).join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
          <p className="tag">Level-3 Hardware Validation: real_data_validated = {String(phase3.data.work_package_c_level3?.real_data_validated ?? false)}</p>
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
