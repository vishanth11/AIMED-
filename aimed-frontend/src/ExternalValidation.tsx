import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { request, download } from "./api";

export default function ExternalValidation() {
  const [selectedId, setSelectedId] = useState("zenodo_7238382");
  const [search, setSearch] = useState("");
  const [trainFrac, setTrainFrac] = useState(0.5);
  const [calFrac, setCalFrac] = useState(0.2);
  const [valResult, setValResult] = useState<any>(null);
  const [valError, setValError] = useState("");
  const [running, setRunning] = useState(false);

  const registry = useQuery({
    queryKey: ["external-datasets", search],
    queryFn: ({ signal }) => request<any>(`/api/v1/external/datasets?q=${encodeURIComponent(search)}`, signal),
  });

  const detail = useQuery({
    queryKey: ["external-dataset-detail", selectedId],
    enabled: Boolean(selectedId),
    queryFn: ({ signal }) => request<any>(`/api/v1/external/datasets/${encodeURIComponent(selectedId)}`, signal),
  });

  const phase4Report = useQuery({
    queryKey: ["phase4-report"],
    queryFn: ({ signal }) => request<any>("/api/v1/external/report", signal),
  });

  async function launchValidation() {
    setRunning(true);
    setValError("");
    try {
      const res = await request<any>("/api/v1/external/validate", undefined, {
        dataset_id: selectedId,
        train_fraction: trainFrac,
        cal_fraction: calFrac,
        save_report: true,
      });
      setValResult(res);
    } catch (err) {
      setValError(err instanceof Error ? err.message : "Validation request failed");
    } finally {
      setRunning(false);
    }
  }

  const datasets = registry.data?.datasets || [];
  const d = detail.data?.dataset;
  const suit = d?.suitability || {};
  const p4 = phase4Report.data;
  const oodTemp = p4?.ood_generalization?.temperature_domain_shift_zenodo_7238382;
  const oodMfr = p4?.ood_generalization?.manufacturer_and_voltage_shift_zenodo_24149337;

  return (
    <section className="panel inset">
      <small>PHASE 4 · EXTERNAL EXPERIMENTAL VALIDATION &amp; DISTRIBUTION SHIFT</small>
      <h3>Public SiC MOSFET Evidence &amp; Subsystem Validation</h3>
      <p>
        External evidence is separated strictly by validation scope. Subsystem checks on public datasets do not imply
        full 2D electro-thermo-mechanical hardware validation (<code>real_data_validated = false</code>).
      </p>

      {/* Separated Evidence Categories */}
      <div className="metric-strip" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "10px", marginBottom: "14px" }}>
        <article className="panel inset">
          <small>1. SYNTHETIC BENCHMARK</small>
          <b>VALIDATED (DIGITAL TWIN)</b>
          <p>100 realizations · Exact planted ground truth (`results_phase3`)</p>
        </article>
        <article className="panel inset">
          <small>2. INDEPENDENT NUMERICAL SOLVER</small>
          <b>VALIDATED (SCIPY FVM)</b>
          <p>`IndependentSiCSolver` 3-physics parity (`results_final`)</p>
        </article>
        <article className="panel inset">
          <small>3. PUBLIC EXPERIMENTAL DATA</small>
          <b>
            {registry.data?.electrical_real_data_validated ? "ELEC VALIDATED" : "PENDING"} ·{" "}
            {registry.data?.thermal_subsystem_status || "THERMAL"}
          </b>
          <p>Zenodo 7238382 (Static 25-175C), 20395811 (3.3kV Rig), 24149337 (OOD)</p>
        </article>
        <article className="panel inset warn">
          <small>4. FULL LAB HARDWARE (2D STRESS + T + I)</small>
          <b>BLOCKED (`real_data_validated: false`)</b>
          <p>Zero public or local strain/stress measurements synchronized with 2D die physics.</p>
        </article>
      </div>

      {/* Dataset Browser */}
      <div className="panel inset" style={{ marginBottom: "14px" }}>
        <small>PUBLIC DATASET REGISTRY ({registry.data?.counts?.total_cataloged || 0} CATALOGED · {registry.data?.counts?.downloaded_raw || 0} DOWNLOADED)</small>
        <div className="formrow" style={{ marginTop: "6px" }}>
          <label>
            Filter registry
            <input
              type="text"
              placeholder="Search Zenodo, Dryad, Strathclyde, DOI..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>
          <label>
            Inspect dataset
            <select value={selectedId} onChange={(e) => { setSelectedId(e.target.value); setValResult(null); setValError(""); }}>
              {datasets.map((item: any) => (
                <option key={item.dataset_id} value={item.dataset_id}>
                  {item.dataset_id} ({item.raw_data_access}) — {item.suitability?.classification}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="table-wrap" style={{ marginTop: "10px" }}>
          <table>
            <thead>
              <tr>
                <th>Dataset ID</th>
                <th>Repository / DOI</th>
                <th>License</th>
                <th>Access</th>
                <th>Domains (E / T / M)</th>
                <th>Suitability Class</th>
              </tr>
            </thead>
            <tbody>
              {datasets.map((item: any) => (
                <tr
                  key={item.dataset_id}
                  onClick={() => { setSelectedId(item.dataset_id); setValResult(null); setValError(""); }}
                  style={{ cursor: "pointer", background: item.dataset_id === selectedId ? "rgba(13, 148, 136, 0.12)" : undefined }}
                >
                  <td><b>{item.dataset_id}</b></td>
                  <td>{item.repository} · {item.doi}</td>
                  <td>{item.license}</td>
                  <td>{item.raw_data_access}</td>
                  <td>
                    E:{item.suitability?.electrical_measurements?.startsWith("Avail") ? "Yes" : "Part/No"} ·{" "}
                    T:{item.suitability?.thermal_measurements?.startsWith("Avail") ? "Yes" : "Cond/No"} ·{" "}
                    M:{item.suitability?.mechanical_measurements?.startsWith("Absent") ? "Absent" : "Other"}
                  </td>
                  <td><span className="badge">{item.suitability?.classification}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Dataset Metadata, Suitability Dashboard, Variable Mapping & Preview */}
      {d && (
        <div className="panel inset" style={{ marginBottom: "14px" }}>
          <small>SELECTED DATASET METADATA &amp; SUITABILITY DASHBOARD</small>
          <h4>{d.title}</h4>
          <p>
            <b>Device:</b> {d.device_identity} · <b>DOI:</b> {d.doi} · <b>License:</b> {d.license} ·{" "}
            <b>Access:</b> {d.raw_data_access}
          </p>
          <p>{d.access_notes}</p>

          <div className="table-wrap" style={{ marginTop: "8px" }}>
            <table>
              <tbody>
                <tr><td><b>Device Compatibility</b></td><td>{suit.device_match}</td><td><b>Architecture</b></td><td>{suit.architecture_match}</td></tr>
                <tr><td><b>Electrical Coverage</b></td><td>{suit.electrical_measurements}</td><td><b>Thermal Coverage</b></td><td>{suit.thermal_measurements}</td></tr>
                <tr><td><b>Mechanical Coverage</b></td><td>{suit.mechanical_measurements}</td><td><b>Geometry Metadata</b></td><td>{suit.geometry_metadata}</td></tr>
                <tr><td><b>Provenance</b></td><td>{suit.experimental_provenance}</td><td><b>Licence Verified</b></td><td>{suit.licence_status}</td></tr>
              </tbody>
            </table>
          </div>

          {detail.data?.processed_available && (
            <>
              <div style={{ marginTop: "10px" }}>
                <b>Data Quality Summary:</b>{" "}
                Accepted={detail.data.quality?.n_accepted}, Rejected={detail.data.quality?.n_rejected},{" "}
                Valid={String(detail.data.quality?.valid)}
              </div>
              {detail.data.variable_mapping && (
                <pre style={{ marginTop: "8px", maxHeight: "140px", overflow: "auto" }}>
                  {JSON.stringify(detail.data.variable_mapping, null, 2)}
                </pre>
              )}
              {detail.data.preview_records?.length > 0 && (
                <div className="table-wrap" style={{ marginTop: "8px", maxHeight: "180px", overflow: "auto" }}>
                  <table>
                    <thead>
                      <tr>
                        {Object.keys(detail.data.preview_records[0]).slice(0, 8).map((k) => <th key={k}>{k}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {detail.data.preview_records.slice(0, 5).map((row: any, ri: number) => (
                        <tr key={ri}>
                          {Object.keys(detail.data.preview_records[0]).slice(0, 8).map((k) => (
                            <td key={k}>{typeof row[k] === "number" ? Number(row[k]).toPrecision(4) : String(row[k])}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Interactive Validation Launch */}
      <div className="panel inset" style={{ marginBottom: "14px" }}>
        <small>RUN SUBSYSTEM VALIDATION &amp; PARTITION EVALUATION</small>
        <div className="formrow" style={{ marginTop: "6px" }}>
          <label>
            Train fraction
            <input type="number" min={0.2} max={0.75} step={0.05} value={trainFrac} onChange={(e) => setTrainFrac(+e.target.value)} />
          </label>
          <label>
            Calibration fraction
            <input type="number" min={0.1} max={0.4} step={0.05} value={calFrac} onChange={(e) => setCalFrac(+e.target.value)} />
          </label>
          <button className="primary" onClick={launchValidation} disabled={running}>
            {running ? "Validating..." : "Run subsystem validation"}
          </button>
          {valResult && (
            <button className="btn" onClick={() => download(valResult.validation_run_id || "external_validation", valResult)}>
              Save validation report
            </button>
          )}
        </div>

        {valError && <p className="warn" role="alert" style={{ marginTop: "8px" }}>{valError}</p>}

        {valResult && (
          <div style={{ marginTop: "10px" }}>
            <p>
              <b>Run ID:</b> <code>{valResult.validation_run_id}</code> · <b>Scope:</b> {valResult.subsystem_scope} ·{" "}
              <b>Status:</b> <span className="badge">{valResult.subsystem_status}</span> ·{" "}
              <b>Full Multi-Physics Validated:</b> <code>{String(valResult.real_data_validated)}</code>
            </p>
            <p className="warn" role="status">{valResult.ood_warning}</p>
            {valResult.custom_split_test_metrics && (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Metric</th><th>Held-Out Test</th><th>Zero-Shot Warm (25-175C)</th><th>Cold OOD (&lt;25C)</th></tr></thead>
                  <tbody>
                    <tr>
                      <td>RMSE</td>
                      <td>{valResult.custom_split_test_metrics.rmse.toFixed(4)}</td>
                      <td>{valResult.zero_shot_warm.rmse.toFixed(4)}</td>
                      <td>{valResult.cold_ood.rmse.toFixed(4)}</td>
                    </tr>
                    <tr>
                      <td>90% Conformal Coverage</td>
                      <td>{(valResult.custom_split_test_metrics.coverage_90 * 100).toFixed(1)}%</td>
                      <td>Zero-shot point law</td>
                      <td>{(valResult.cold_ood.coverage_90 * 100).toFixed(1)}% (OOD collapse)</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            )}
            {valResult.splits && (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Thermal Split</th><th>RMSE (K)</th><th>NRMSE</th><th>Bias (K)</th><th>90% Coverage</th></tr></thead>
                  <tbody>
                    <tr><td>Train (0-50%)</td><td>{valResult.splits.train_0_50pct.rmse.toFixed(3)}</td><td>{valResult.splits.train_0_50pct.nrmse.toFixed(3)}</td><td>{valResult.splits.train_0_50pct.bias.toFixed(3)}</td><td>—</td></tr>
                    <tr><td>Cal (50-70%)</td><td>{valResult.splits.cal_50_70pct.rmse.toFixed(3)}</td><td>{valResult.splits.cal_50_70pct.nrmse.toFixed(3)}</td><td>{valResult.splits.cal_50_70pct.bias.toFixed(3)}</td><td>—</td></tr>
                    <tr><td>Held-out Test (70-100%)</td><td>{valResult.splits.heldout_test_70_100pct.rmse.toFixed(3)}</td><td>{valResult.splits.heldout_test_70_100pct.nrmse.toFixed(3)}</td><td>{valResult.splits.heldout_test_70_100pct.bias.toFixed(3)}</td><td>{(valResult.splits.heldout_test_70_100pct.conformal_90_coverage * 100).toFixed(1)}%</td></tr>
                  </tbody>
                </table>
              </div>
            )}
            {valResult.regimes && (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Regime</th><th>Status</th><th>RMSE (log E)</th><th>90% Coverage</th><th>OOD Flagged</th></tr></thead>
                  <tbody>
                    {Object.values(valResult.regimes).map((rg: any, i: number) => (
                      <tr key={i}>
                        <td>{rg.regime}</td>
                        <td><span className="badge">{rg.status}</span></td>
                        <td>{rg.rmse.toFixed(3)}</td>
                        <td>{(rg.coverage_90 * 100).toFixed(1)}%</td>
                        <td>{(rg.ood_flagged_fraction * 100).toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Saved Phase 4 OOD & Discovery Summary */}
      {p4 && (
        <div className="panel inset">
          <small>SAVED PHASE 4 CROSS-REGIME OOD &amp; REAL-DATA DISCOVERY SUMMARY (`results_phase4`)</small>
          <div className="table-wrap" style={{ marginTop: "8px" }}>
            <table>
              <thead><tr><th>Regime / Dataset</th><th>Detector Status</th><th>RMSE</th><th>90% Coverage</th><th>Conformal Guarantee Claimed</th></tr></thead>
              <tbody>
                {oodTemp && (
                  <>
                    <tr><td>Zenodo 7238382 ID (25-130C)</td><td>{oodTemp.in_distribution_25_130C.status}</td><td>{oodTemp.in_distribution_25_130C.rmse.toFixed(4)}</td><td>{(oodTemp.in_distribution_25_130C.coverage_90 * 100).toFixed(1)}%</td><td>{String(oodTemp.in_distribution_25_130C.conformal_guarantee_claimed)}</td></tr>
                    <tr><td>Zenodo 7238382 Near Shift (130-175C)</td><td>{oodTemp.near_shift_130_175C.status}</td><td>{oodTemp.near_shift_130_175C.rmse.toFixed(4)}</td><td>{(oodTemp.near_shift_130_175C.coverage_90 * 100).toFixed(1)}%</td><td>{String(oodTemp.near_shift_130_175C.conformal_guarantee_claimed)}</td></tr>
                    <tr><td>Zenodo 7238382 Cold OOD (&lt;25C)</td><td><b>{oodTemp.cold_ood_minus48_25C.status}</b></td><td>{oodTemp.cold_ood_minus48_25C.rmse.toFixed(4)}</td><td>{(oodTemp.cold_ood_minus48_25C.coverage_90 * 100).toFixed(1)}%</td><td>{String(oodTemp.cold_ood_minus48_25C.conformal_guarantee_claimed)}</td></tr>
                  </>
                )}
                {oodMfr && (
                  <>
                    <tr><td>Zenodo 24149337 ID (4 Mfrs)</td><td>{oodMfr.id_4_manufacturers.status}</td><td>{oodMfr.id_4_manufacturers.rmse.toFixed(3)}</td><td>{(oodMfr.id_4_manufacturers.coverage_90 * 100).toFixed(1)}%</td><td>{String(oodMfr.id_4_manufacturers.conformal_guarantee_claimed)}</td></tr>
                    <tr><td>Zenodo 24149337 OOD Mfr (Wolf/Gene)</td><td>{oodMfr.ood_heldout_wolfspeed_genesic.status}</td><td>{oodMfr.ood_heldout_wolfspeed_genesic.rmse.toFixed(3)}</td><td>{(oodMfr.ood_heldout_wolfspeed_genesic.coverage_90 * 100).toFixed(1)}%</td><td>{String(oodMfr.ood_heldout_wolfspeed_genesic.conformal_guarantee_claimed)}</td></tr>
                    <tr><td>Zenodo 24149337 Extreme OOD (3.3kV Lab DPT)</td><td><b>{oodMfr.ood_3300V_lab_dpt_genesic.status}</b></td><td>{oodMfr.ood_3300V_lab_dpt_genesic.rmse.toFixed(3)}</td><td>{(oodMfr.ood_3300V_lab_dpt_genesic.coverage_90 * 100).toFixed(1)}%</td><td>{String(oodMfr.ood_3300V_lab_dpt_genesic.conformal_guarantee_claimed)}</td></tr>
                  </>
                )}
              </tbody>
            </table>
          </div>
          <p style={{ marginTop: "8px" }}>
            <b>Real-Data Discovery Verdict:</b>{" "}
            Electrical candidate: <code>{p4.real_data_discovery?.electrical_subsystem_discovery?.candidate_expression}</code>{" "}
            (<code>NRMSE={p4.real_data_discovery?.electrical_subsystem_discovery?.fit_nrmse?.toFixed(4)}</code>) ·{" "}
            Coupled stress terms <code>a2, a3</code>:{" "}
            <b>{p4.real_data_discovery?.coupled_stress_mobility_verdict?.a2_sigma_h}</b>.
          </p>
        </div>
      )}
    </section>
  );
}
