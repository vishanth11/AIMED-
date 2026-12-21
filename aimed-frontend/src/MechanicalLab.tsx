import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { request, download } from "./api";

function StressHeatmap({ grid, label, unit }: { grid: number[][]; label: string; unit: string }) {
  const flat = grid.flat();
  const min = Math.min(...flat);
  const max = Math.max(...flat);
  const span = Math.max(max - min, 1e-6);
  const rows = grid.length;
  const cols = grid[0]?.length || 1;
  return (
    <div className="panel inset">
      <small>{label} ({min.toFixed(2)} .. {max.toFixed(2)} {unit})</small>
      <svg viewBox={`0 0 ${cols * 20} ${rows * 20}`} style={{ width: "100%", maxWidth: "240px", height: "auto", marginTop: "6px", borderRadius: "6px" }}>
        {grid.map((row, j) =>
          row.map((val, i) => {
            const t = (val - min) / span;
            const r = Math.round(30 + t * 195);
            const g = Math.round(130 - Math.abs(t - 0.5) * 90);
            const b = Math.round(210 - t * 170);
            return (
              <rect
                key={`${j}-${i}`}
                x={i * 20}
                y={(rows - 1 - j) * 20}
                width={20}
                height={20}
                fill={`rgb(${r},${g},${b})`}
              >
                <title>{`(${i},${j}): ${val.toFixed(2)} ${unit}`}</title>
              </rect>
            );
          }),
        )}
      </svg>
    </div>
  );
}

export default function MechanicalLab() {
  const qc = useQueryClient();
  const [campName, setCampName] = useState("4H-SiC Die Four-Point Bending E0-E5");
  const [orientation, setOrientation] = useState("c_axis_4deg_offcut");
  const [mode, setMode] = useState("plane_strain");
  const [deltaT, setDeltaT] = useState(75);
  const [bendingMPa, setBendingMPa] = useState(40);
  const [stressRes, setStressRes] = useState<any>(null);
  const [stressBusy, setStressBusy] = useState(false);
  const [campMsg, setCampMsg] = useState("");

  const p5 = useQuery({
    queryKey: ["phase5-report"],
    queryFn: ({ signal }) => request<any>("/api/v1/experiments/phase5/report", signal),
  });

  const campaigns = useQuery({
    queryKey: ["phase5-campaigns"],
    queryFn: ({ signal }) => request<any>("/api/v1/experiments/campaigns", signal),
  });

  async function createNewCampaign() {
    setCampMsg("");
    try {
      const c = await request<any>("/api/v1/experiments/campaigns", undefined, {
        name: campName,
        specimen_pathway: "bare_4h_sic_mosfet_die",
        loading_method: "four_point_bending",
        crystal_orientation: orientation,
        is_real_hardware: false,
      });
      setCampMsg(`Created planned campaign ${c.campaign_id} (${c.status})`);
      qc.invalidateQueries({ queryKey: ["phase5-campaigns"] });
    } catch (e) {
      setCampMsg(e instanceof Error ? e.message : "Failed to create campaign");
    }
  }

  async function runStressRecon() {
    setStressBusy(true);
    try {
      const res = await request<any>("/api/v1/experiments/stress/reconstruct", undefined, {
        nx: 9,
        ny: 9,
        delta_T_K: deltaT,
        bending_MPa: bendingMPa,
        orientation,
        mode,
        n_mc: 15,
      });
      setStressRes(res);
    } finally {
      setStressBusy(false);
    }
  }

  const d = p5.data;
  const flags = d?.validation_flags || campaigns.data?.validation_flags || {};
  const synthFact = d?.controlled_synthetic_mechanical_benchmark?.factorial_e0_e3_reconstruction_discovery;
  const synthPassive = d?.controlled_synthetic_mechanical_benchmark?.passive_confounded_benchmark;
  const realIdent = d?.real_data_stress_identifiability;
  const oedRows = d?.mechanical_oed_protocol?.recommended_order || [];
  const thermMods = d?.thermal_hierarchy?.models || [];

  return (
    <section className="panel inset">
      <small>PHASE 5 · MECHANICAL COUPLING RESEARCH LAB</small>
      <h3>Controlled Mechanical Stress Reconstruction, Identifiability &amp; OED</h3>
      <p>
        Investigates whether mechanical stress contributes an identifiable transport coupling beyond temperature.
        Model-inferred stress fields and synthetic factorial checks are strictly separated from hardware validation.
      </p>

      {/* Independent Multi-Domain Status Strip */}
      <div className="metric-strip" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))", gap: "10px", marginBottom: "14px" }}>
        <article className="panel inset">
          <small>ELECTRICAL REAL DATA</small>
          <b>{String(Boolean(flags.electrical_real_data_validated)).toUpperCase()}</b>
          <p>Static 25-175C (`zenodo_7238382`)</p>
        </article>
        <article className="panel inset warn">
          <small>THERMAL REAL DATA</small>
          <b>{String(Boolean(flags.thermal_real_data_validated)).toUpperCase()}</b>
          <p>`THERMAL_PARTIAL` (`zenodo_20395811`)</p>
        </article>
        <article className="panel inset warn">
          <small>MECHANICAL REAL DATA</small>
          <b>{String(Boolean(flags.mechanical_real_data_validated)).toUpperCase()}</b>
          <p>Awaiting controlled 4PB + DIC rig</p>
        </article>
        <article className="panel inset warn">
          <small>COUPLED / FULL VALIDATED</small>
          <b>real_data_validated = {String(Boolean(flags.real_data_validated))}</b>
          <p>Requires synchronized E-T-M campaign</p>
        </article>
      </div>

      {/* 1. Campaign Manager */}
      <div className="panel inset" style={{ marginBottom: "14px" }}>
        <small>1. EXPERIMENTAL CAMPAIGN REGISTRY ({campaigns.data?.campaigns?.length || 0} REGISTERED)</small>
        <div className="formrow" style={{ marginTop: "6px" }}>
          <label>
            Campaign title
            <input type="text" value={campName} onChange={(e) => setCampName(e.target.value)} />
          </label>
          <button className="primary" onClick={createNewCampaign}>Register planned campaign</button>
          {d && (
            <button className="btn" onClick={() => download("phase5_report", d)}>Export Phase 5 JSON</button>
          )}
        </div>
        {campMsg && <p role="status" style={{ marginTop: "6px" }}>{campMsg}</p>}
      </div>

      {/* 2. Inverse Anisotropic 4H-SiC Stress Reconstruction Viewer */}
      <div className="panel inset" style={{ marginBottom: "14px" }}>
        <small>2. 4H-SiC ANISOTROPIC STRESS RECONSTRUCTION (MODEL-INFERRED FROM BOUNDARY / SURFACE STRAIN)</small>
        <div className="formrow" style={{ marginTop: "6px" }}>
          <label>
            Crystal orientation
            <select value={orientation} onChange={(e) => setOrientation(e.target.value)}>
              <option value="c_axis_4deg_offcut">4H-SiC 4-deg offcut (Kamitani Cij)</option>
              <option value="c_axis_vertical">4H-SiC [0001] vertical (Kamitani Cij)</option>
              <option value="isotropic_approx">Isotropic SiC (410 GPa reference)</option>
            </select>
          </label>
          <label>
            2D Elasticity assumption
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="plane_strain">Plane strain (nonzero sigma_zz)</option>
              <option value="plane_stress">Plane stress (sigma_zz = 0)</option>
            </select>
          </label>
          <label>
            Delta T (K)
            <input type="number" value={deltaT} onChange={(e) => setDeltaT(+e.target.value)} />
          </label>
          <label>
            Applied 4PB moment (MPa)
            <input type="number" value={bendingMPa} onChange={(e) => setBendingMPa(+e.target.value)} />
          </label>
          <button className="primary" onClick={runStressRecon} disabled={stressBusy}>
            {stressBusy ? "Reconstructing..." : "Reconstruct stress + MC UQ"}
          </button>
        </div>

        {stressRes && (
          <div style={{ marginTop: "10px" }}>
            <p>
              <b>Run:</b> <code>{stressRes.run_id}</code> · <b>Channel &sigma;<sub>h</sub>:</b>{" "}
              <code>{stressRes.channel_hydrostatic_stress_MPa.toFixed(2)} &plusmn; {stressRes.channel_sigma_h_std_MPa.toFixed(2)} MPa</code>{" "}
              (90% MC CI: [{stressRes.channel_sigma_h_ci90_MPa[0].toFixed(2)}, {stressRes.channel_sigma_h_ci90_MPa[1].toFixed(2)}]) ·{" "}
              <b>Plane-strain vs Plane-stress &Delta;:</b> <code>{stressRes.plane_strain_vs_plane_stress_rmse_MPa.toFixed(2)} MPa</code>
            </p>
            <p className="warn">{stressRes.distinction_note}</p>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "10px" }}>
              <StressHeatmap grid={stressRes.fields.sigma_h_MPa} label="Reconstructed Hydrostatic Stress" unit="MPa" />
              <StressHeatmap grid={stressRes.fields.sigma_h_std_MPa} label="Propagated MC Uncertainty SD" unit="MPa" />
            </div>
          </div>
        )}
      </div>

      {/* 3. Identifiability, Discovery & Thermal Hierarchy */}
      {d && (
        <div className="panel inset" style={{ marginBottom: "14px" }}>
          <small>3. REAL-DATA vs. FACTORIAL STRESS COUPLING IDENTIFIABILITY &amp; THERMAL HIERARCHY</small>
          <div className="table-wrap" style={{ marginTop: "8px" }}>
            <table>
              <thead><tr><th>Campaign / Benchmark</th><th>Origin</th><th>Status / Verdict</th><th>Corr(&theta;, s)</th><th>Cond(F)</th><th>Discovered / Candidate Law</th></tr></thead>
              <tbody>
                <tr>
                  <td>Zenodo 7238382 (Public Static)</td>
                  <td>Real public data</td>
                  <td><b>{realIdent?.verdict_code}</b></td>
                  <td>N/A (s=0)</td>
                  <td>Singular</td>
                  <td>Temperature only (stress unidentifiable)</td>
                </tr>
                <tr>
                  <td>Passive Self-Heating</td>
                  <td>Synthetic verification</td>
                  <td><span className="badge">{synthPassive?.status}</span></td>
                  <td>{synthPassive?.corr_theta_stress?.toFixed(3)}</td>
                  <td>{synthPassive?.fim?.condition_number?.toFixed(0)}</td>
                  <td>Confounded (H0/H1/H2 collinear)</td>
                </tr>
                <tr>
                  <td>Controlled E0-E3 4PB + EIV UQ</td>
                  <td>Synthetic factorial bench</td>
                  <td><span className="badge">{synthFact?.status}</span></td>
                  <td>{synthFact?.identifiability?.corr_theta_stress?.toFixed(3)}</td>
                  <td>{synthFact?.identifiability?.fim?.condition_number?.toFixed(0)}</td>
                  <td><code>{synthFact?.discovered_expression}</code></td>
                </tr>
              </tbody>
            </table>
          </div>

          <h4 style={{ marginTop: "12px" }}>Zenodo 20395811 Thermal Model Hierarchy (`heldout_test 70-100%`)</h4>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Model</th><th>Params</th><th>Held-Out RMSE (K)</th><th>90% Coverage</th><th>Held-Out BIC</th></tr></thead>
              <tbody>
                {thermMods.map((m: any) => (
                  <tr key={m.model_id}>
                    <td><b>{m.model_id}</b></td>
                    <td>{m.n_params}</td>
                    <td>{m.heldout_test.rmse.toFixed(4)}</td>
                    <td>{(m.heldout_test.conformal_90_coverage * 100).toFixed(1)}%</td>
                    <td>{m.heldout_test.heldout_bic.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 4. Active Experiment Planner (Human-in-the-Loop Approval) */}
      <div className="panel inset">
        <small>SIMULATED MECHANICAL DESIGN BENCHMARK</small>
        <p>Conditions and screening thresholds in this historical benchmark are synthetic. Use documented specimen and equipment limits in the Experimental Design Lab for a physical campaign.</p>
        <div className="table-wrap" style={{ marginTop: "8px" }}>
          <table>
            <thead><tr><th>Candidate</th><th>Target Params</th><th>Pred D-opt Gain</th><th>Required Sensors</th><th>Feasibility Status</th></tr></thead>
            <tbody>
              {oedRows.map((r: any) => (
                <tr key={r.candidate_id}>
                  <td><b>{r.label}</b></td>
                  <td>{(r.target_params || []).join(", ")}</td>
                  <td>{r.predicted_d_opt_gain != null ? `+${r.predicted_d_opt_gain.toFixed(3)}` : "Filtered"}</td>
                  <td>{(r.required_sensors || []).join("; ")}</td>
                  <td><span className="badge">{r.feasibility_status === "FEASIBLE_PENDING_LAB_REVIEW"
                    ? "Within benchmark bounds" : "Outside benchmark bounds"}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
