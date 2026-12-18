"""AIMED — Fully Integrated 9-Page Competition & Research Streamlit Application.

Launch with:
    streamlit run app.py
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import numpy as np
import plotly.graph_objects as go
import streamlit as st
import torch

from aimed.active_oed import build_candidate_pool, rank_candidate_experiments
from aimed.config import apply_profile, load_config
from aimed.constraints import evaluate_decoys_and_ablation
from aimed.data import OperatingCondition, generate_dataset, select_sensor_coords
from aimed.discovery import discover_coupling
from aimed.identifiability import analyze_identifiability
from aimed.metrics import coefficient_relative_errors, evaluate_regime_nrmse, term_precision_recall
from aimed.models import COUPLING_GRAPH, compare_model_a_vs_b, get_model_spec, run_simulation
from aimed.uncertainty import run_bootstrap_ensemble
from aimed.validation import IndependentSiCSolver, ingest_real_measurements


st.set_page_config(page_title="AIMED — Multi-Physics Equation Discovery", layout="wide")


def _load_saved_report() -> dict | None:
    for p in (Path("results_final/reports/final_report.json"), Path("results_aimed/aimed_report.json")):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return None


if "cfg_profile" not in st.session_state:
    st.session_state.cfg_profile = "quick"
if "sim_result" not in st.session_state:
    st.session_state.sim_result = None
if "ab_cmp" not in st.session_state:
    st.session_state.ab_cmp = None
if "disc_res" not in st.session_state:
    st.session_state.disc_res = None
if "disc_ds" not in st.session_state:
    st.session_state.disc_ds = None
if "ident_rep" not in st.session_state:
    st.session_state.ident_rep = None
if "ens_res" not in st.session_state:
    st.session_state.ens_res = None
if "oed_ds" not in st.session_state:
    st.session_state.oed_ds = None
if "oed_hist" not in st.session_state:
    st.session_state.oed_hist = []

base_cfg = load_config()
saved_report = _load_saved_report()

PAGES = [
    "1. Project Introduction",
    "2. Simulation Controls",
    "3. Physical Visualization",
    "4. Model A vs Model B",
    "5. AI Equation Discovery",
    "6. Identifiability",
    "7. Uncertainty",
    "8. Active Experiment Design",
    "9. Validation",
]

with st.sidebar:
    st.title("AIMED Platform")
    page = st.radio("Navigation", PAGES)
    st.divider()
    st.session_state.cfg_profile = st.selectbox(
        "Execution Profile", ["quick", "standard", "full"], index=["quick", "standard", "full"].index(st.session_state.cfg_profile)
    )
    cfg = apply_profile(base_cfg, st.session_state.cfg_profile)
    st.caption(f"Grid: {cfg['solver']['nx']}x{cfg['solver']['ny']} | Steps: {cfg['solver']['steps']} | Seed: {cfg['seed']}")


def _ensure_sim() -> object:
    if st.session_state.sim_result is None:
        cond = OperatingCondition(vds_V=12.0, vgs_V=12.0, tamb_K=333.15, side_mode="free", top_traction_MPa=0.0)
        st.session_state.sim_result = run_simulation("FULL", cond, cfg)
    return st.session_state.sim_result


# --------------------------------------------------------------------------- #
# Page 1: Project Introduction
# --------------------------------------------------------------------------- #
if page == PAGES[0]:
    st.title("AIMED — Active Identifiability-Aware Multi-Physics Equation Discovery")
    st.caption("Working research prototype (not claimed as universally novel over FEML / PI-SGA / SiC ETM literature).")
    st.markdown(
        """
**Research Objective:** Discover potentially missing electro-thermo-mechanical coupling laws in a reduced 2D 4H-SiC vertical power MOSFET model from sparse, noisy, and partially observed data, while quantifying identifiability, uncertainty, physical admissibility, and the next most informative experiment.

**Core Feedback Loop:**
`Discover -> Check Identifiability -> Quantify Uncertainty -> Select Next Experiment -> Simulate Model A -> Rediscover`
"""
    )
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Physical Coupling Graph")
        for edge, info in COUPLING_GRAPH.items():
            st.write(f"- **{edge}** ({info['source']} → {info['target']}): {info['mechanism']}")
    with c2:
        st.subheader("Verified Benchmark Snapshot")
        if saved_report is None:
            st.info("No saved report found yet. Run `python -m aimed.pipeline` or use pages 2–9 interactively.")
        else:
            meta = saved_report.get("metadata", {})
            st.write(f"- Profile: `{meta.get('profile', 'legacy')}` | Grid: `{meta.get('nx', '?')}x{meta.get('ny', '?')}`")
            best_s = saved_report.get("best_schedule", "joint")
            s1 = saved_report["stage1_all_schedules"][best_s]
            st.write(f"- Best discovery (`{best_s}`): `{s1['pysindy_expr']}` (Test NRMSE: **{s1['test_nrmse']*100:.2f}%**)")
            st.write(f"- Level-2 Independent Solver NRMSE: **{saved_report['validation']['level2_independent_solver_unseen_nrmse']*100:.2f}%**")
            st.write(f"- Level-3 Real Device Validated: **{saved_report['validation']['level3']['real_data_validated']}**")


# --------------------------------------------------------------------------- #
# Page 2: Simulation Controls
# --------------------------------------------------------------------------- #
elif page == PAGES[1]:
    st.header("2. Simulation Controls (Model A & Model B)")
    c1, c2, c3 = st.columns(3)
    with c1:
        mtype = st.selectbox("Model Hypothesis", ["FULL", "BASELINE", "TEMPERATURE_ONLY", "STRESS_ONLY", "NO_INTERACTION", "CONSTANT_PROPERTY"])
        vds_V = st.slider("Drain Voltage V_ds (V)", 2.0, 20.0, 12.0, 1.0)
        vgs_V = st.slider("Gate Voltage V_gs (V)", 6.0, 18.0, 12.0, 1.0)
    with c2:
        tamb_C = st.slider("Ambient Temperature (°C)", 0.0, 150.0, 60.0, 5.0)
        end_t = st.slider("Dimensionless End Time", 0.1, 1.0, float(cfg["solver"]["end_time_nd"]), 0.1)
        layout = st.selectbox("Sensor Placement", ["spread", "top_only", "channel_heavy"])
    with c3:
        side_mode = st.selectbox("Mechanical Side BC", ["free", "clamped"])
        top_traction = st.slider("Top Package Traction (MPa)", 0.0, 60.0, 0.0, 10.0)
        res_nx = st.slider("Grid Resolution (N x N)", 7, 17, int(cfg["solver"]["nx"]), 2)

    if st.button("Run Simulation", type="primary"):
        try:
            cfg_run = dict(cfg)
            cfg_run["solver"] = {**cfg["solver"], "nx": res_nx, "ny": res_nx, "end_time_nd": end_t}
            sensors = select_sensor_coords(res_nx, res_nx, n_sensors=4, layout=layout)
            cond = OperatingCondition(vds_V=vds_V, vgs_V=vgs_V, tamb_K=tamb_C + 273.15, side_mode=side_mode, top_traction_MPa=top_traction)
            with st.spinner("Running 2D electro-thermo-mechanical solver..."):
                st.session_state.sim_result = run_simulation(mtype, cond, cfg_run, sensor_coords=sensors)
            st.success(f"Completed {mtype} in {st.session_state.sim_result.runtime_s:.3f}s")
        except Exception as exc:
            st.error(f"Simulation failed: {exc}")

    res = _ensure_sim()
    out = res.outputs[0]
    st.subheader(f"Active Model: {res.spec.name}")
    st.code(f"mu/mu0 = {res.spec.sympy_expr}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Final Drain Current (nd)", f"{out.current_id[-1].item():.4f}")
    m2.metric("Peak Temperature (K)", f"{(out.theta[-1].max().item()*300 + 300):.2f} K")
    m3.metric("Max |sigma_h| (MPa)", f"{(out.sigma_h[-1].abs().max().item()*100):.2f} MPa")
    m4.metric("Converged", str(out.diagnostics["converged"]))


# --------------------------------------------------------------------------- #
# Page 3: Physical Visualization
# --------------------------------------------------------------------------- #
elif page == PAGES[2]:
    st.header("3. 2D Physical Field Visualization")
    res = _ensure_sim()
    out = res.outputs[0]

    field_choice = st.selectbox(
        "Select 2D Field (Final Time Step)",
        ["Temperature (K)", "Electric Potential phi (nd)", "Current Density |J| (nd)", "Joule Heating Q_J (nd)", "Displacement |u| (nd)", "Hydrostatic Stress sigma_h (MPa)"],
    )
    if field_choice == "Temperature (K)":
        z = out.theta[-1].cpu().numpy() * 300.0 + 300.0
        cmap, unit = "Inferno", "K"
    elif field_choice == "Electric Potential phi (nd)":
        z = out.phi[-1].cpu().numpy()
        cmap, unit = "Viridis", "nd"
    elif field_choice == "Current Density |J| (nd)":
        z = torch.sqrt(out.jx[-1] ** 2 + out.jy[-1] ** 2).cpu().numpy()
        cmap, unit = "Plasma", "nd"
    elif field_choice == "Joule Heating Q_J (nd)":
        z = out.q_joule[-1].cpu().numpy()
        cmap, unit = "Hot", "nd"
    elif field_choice == "Displacement |u| (nd)":
        z = torch.sqrt(out.ux[-1] ** 2 + out.uy[-1] ** 2).cpu().numpy()
        cmap, unit = "Cividis", "nd"
    else:
        z = out.sigma_h[-1].cpu().numpy() * 100.0
        cmap, unit = "RdBu", "MPa"

    c1, c2 = st.columns(2)
    with c1:
        fig_hm = go.Figure(data=go.Heatmap(z=z, colorscale=cmap, colorbar_title=unit))
        fig_hm.update_layout(title=f"{field_choice} ({res.model_type})", xaxis_title="x node", yaxis_title="y node")
        st.plotly_chart(fig_hm, use_container_width=True)
    with c2:
        t_steps = np.arange(1, len(out.current_id) + 1)
        fig_ts = go.Figure()
        fig_ts.add_trace(go.Scatter(x=t_steps, y=out.current_id.cpu().numpy(), mode="lines+markers", name="Drain Current I_d (nd)"))
        fig_ts.update_layout(title="Transient Drain Current Trajectory", xaxis_title="Time Step", yaxis_title="I_d (nd)")
        st.plotly_chart(fig_ts, use_container_width=True)


# --------------------------------------------------------------------------- #
# Page 4: Model A vs Model B
# --------------------------------------------------------------------------- #
elif page == PAGES[3]:
    st.header("4. Model A (Reference) vs Model B (Incomplete-Physics Baseline)")
    b_variant = st.selectbox("Select Model B Variant", ["BASELINE", "TEMPERATURE_ONLY", "STRESS_ONLY", "NO_INTERACTION", "CONSTANT_PROPERTY"])
    if st.button("Run Fair Model A vs Model B Comparison", type="primary"):
        with st.spinner("Running matched Model A and Model B trajectories..."):
            st.session_state.ab_cmp = compare_model_a_vs_b(cfg, model_b_type=b_variant)

    if st.session_state.ab_cmp is not None:
        cmp_d = st.session_state.ab_cmp
        st.write(f"Fair Comparison Verified: **{cmp_d['fair_comparison_verified']}**")
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Model A (FULL)")
            st.code(cmp_d["model_a"]["expr"])
            st.write("Active edges:", cmp_d["model_a"]["active_edges"])
        with c2:
            st.subheader(f"Model B ({cmp_d['model_b']['type']})")
            st.code(cmp_d["model_b"]["expr"])
            st.write("Omitted terms:", cmp_d["model_b"]["omitted_terms"])

        st.subheader("Discrepancy Metrics (Model B vs Model A)")
        st.json(cmp_d["discrepancy_b_vs_a"])

        id_a = cmp_d["res_a"].outputs[-1].current_id.cpu().numpy()
        id_b = cmp_d["res_b"].outputs[-1].current_id.cpu().numpy()
        fig_ab = go.Figure()
        fig_ab.add_trace(go.Scatter(y=id_a, mode="lines+markers", name="Model A (FULL)"))
        fig_ab.add_trace(go.Scatter(y=id_b, mode="lines+markers", name=f"Model B ({cmp_d['model_b']['type']})"))
        fig_ab.update_layout(title="Drain Current Comparison on High-Stress Operating Point", xaxis_title="Time Step", yaxis_title="I_d (nd)")
        st.plotly_chart(fig_ab, use_container_width=True)


# --------------------------------------------------------------------------- #
# Page 5: AI Equation Discovery
# --------------------------------------------------------------------------- #
elif page == PAGES[4]:
    st.header("5. Live AI Equation Discovery")
    c1, c2, c3 = st.columns(3)
    sched = c1.selectbox("Discovery Schedule", ["joint", "hybrid", "staged"])
    noise_lvl = c2.selectbox("Observation Noise", [0.0, 0.01, 0.05, 0.10], index=1)
    use_pysr_flag = c3.checkbox("Also run PySR (subprocess Julia)", value=False)

    if st.button("Run Live Discovery", type="primary"):
        with st.spinner("Generating Model A observations and training LearnableCoupling..."):
            ds = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=noise_lvl, n_sensors=4)
            prof = cfg["profiles"][st.session_state.cfg_profile]
            res = discover_coupling(
                cfg, ds, schedule=sched, stage_a_steps=int(prof["stage_a_steps"]), stage_b_steps=int(prof["stage_b_steps"]), use_pysr=use_pysr_flag
            )
            st.session_state.disc_ds = ds
            st.session_state.disc_res = res

    if st.session_state.disc_res is not None:
        res = st.session_state.disc_res
        ds = st.session_state.disc_ds
        truth = ds["evaluation_only"]["spec"].sympy_expr
        true_c = ds["evaluation_only"]["spec"].true_coeffs
        pr = term_precision_recall(res.pysindy_expr, truth, tol=0.03)
        rel_e = coefficient_relative_errors(res.coeffs, true_c)
        test_nrmse = evaluate_regime_nrmse(cfg, ds, res, "test_idx")

        st.subheader("Discovered Candidate Equation")
        st.code(f"STLSQ/SymPy: mu/mu0 = {res.pysindy_expr}")
        if res.pysr_expr is not None:
            st.code(f"PySR/SymPy : mu/mu0 = {res.pysr_expr}")
        st.code(f"Ground Truth: mu/mu0 = {truth}")

        m1, m2, m3 = st.columns(3)
        m1.metric("Precision / Recall", f"{pr['precision']:.2f} / {pr['recall']:.2f}")
        m2.metric("Unseen Regime Test NRMSE", f"{test_nrmse*100:.2f}%")
        m3.metric("Optimizer Evals", f"{res.n_evals}")
        st.json({"coeffs": res.coeffs, "relative_errors": rel_e})


# --------------------------------------------------------------------------- #
# Page 6: Identifiability
# --------------------------------------------------------------------------- #
elif page == PAGES[5]:
    st.header("6. Identifiability Analysis (JVP Sensitivity, FIM, True Profiles)")
    include_mech = st.checkbox("Include Mechanical Clamp Interventions", value=True)
    compute_prof = st.checkbox("Compute True Nonlinear Profile Likelihoods", value=True)

    if st.button("Run Live Identifiability Analysis", type="primary"):
        with st.spinner("Computing forward-mode JVP sensitivity, FIM, and profile likelihoods..."):
            ds_id = generate_dataset(cfg, noise_level=0.01, n_sensors=4, include_mechanical_variants=include_mech)
            st.session_state.ident_rep = analyze_identifiability(cfg, ds_id["observables"], compute_true_profiles=compute_prof)

    if st.session_state.ident_rep is not None:
        rep = st.session_state.ident_rep
        if rep.overall_status != "Identifiable":
            st.warning(f"Status: **{rep.overall_status}** — {rep.message}")
        else:
            st.success(f"Status: **{rep.overall_status}** — {rep.message}")

        st.write(f"FIM Condition Number: **{rep.condition_number:.2f}** | Eigenvalues: `{[round(float(e), 3) for e in rep.eigenvalues]}`")
        st.json({"term_status": rep.term_status, "cramer_rao_se": rep.cramer_rao_se, "profile_intervals": rep.profile_intervals})

        c1, c2 = st.columns(2)
        with c1:
            fig_f = go.Figure(data=go.Heatmap(z=rep.fim, x=["a1", "a2", "a3"], y=["a1", "a2", "a3"], colorscale="Blues"))
            fig_f.update_layout(title="Fisher Information Matrix (FIM)")
            st.plotly_chart(fig_f, use_container_width=True)
        with c2:
            if rep.profile_curves:
                fig_p = go.Figure()
                for pname, pdata in rep.profile_curves.items():
                    fig_p.add_trace(go.Scatter(x=pdata["grid"], y=pdata["delta_chi2"], mode="lines+markers", name=pname))
                fig_p.add_hline(y=3.841, line_dash="dash", line_color="red", annotation_text="95% chi2")
                fig_p.update_layout(title="True Nonlinear Profile Likelihoods", xaxis_title="Parameter Value", yaxis_title="Delta chi^2")
                st.plotly_chart(fig_p, use_container_width=True)


# --------------------------------------------------------------------------- #
# Page 7: Uncertainty
# --------------------------------------------------------------------------- #
elif page == PAGES[6]:
    st.header("7. Bootstrap Ensemble Uncertainty & Calibration")
    n_ens = st.slider("Bootstrap Ensemble Members", 2, 8, 3)
    if st.button("Run Live Bootstrap Ensemble", type="primary"):
        with st.spinner("Training bootstrap ensemble..."):
            ds_u = generate_dataset(cfg, noise_level=0.01, n_sensors=4)
            st.session_state.ens_res = run_bootstrap_ensemble(cfg, ds_u, n_members=n_ens)

    if st.session_state.ens_res is not None:
        ens = st.session_state.ens_res
        st.subheader("Live Bootstrap Summary")
        st.json({"term_frequencies": ens["term_frequencies"], "form_counts": ens["form_counts"], "coeff_summary": ens["coeff_summary"]})

    if saved_report is not None:
        st.subheader(f"Saved Multi-Trial Calibration (N={saved_report['uncertainty']['trials']} trials)")
        st.json(saved_report["uncertainty"])


# --------------------------------------------------------------------------- #
# Page 8: Active Experiment Design
# --------------------------------------------------------------------------- #
elif page == PAGES[7]:
    st.header("8. Active Experiment Design (Interactive Closed Loop)")
    if st.session_state.oed_ds is None:
        st.session_state.oed_ds = generate_dataset(cfg, noise_level=0.01, n_sensors=4, include_mechanical_variants=False)
        st.session_state.oed_cands = build_candidate_pool(cfg)

    ds_o = st.session_state.oed_ds
    obs_o = ds_o["observables"]
    ranked = rank_candidate_experiments(cfg, obs_o, obs_o["train_idx"], st.session_state.oed_cands)

    st.subheader("Ranked Candidate Experiments")
    if ranked:
        rows = [
            {
                "Candidate": r["candidate"].label,
                "Type": r["candidate"].kind,
                "D-Optimal Gain": round(r["d_opt_gain"], 4),
                "Discrimination": round(r["discrimination_score"], 4),
                "Total Score": round(r["total_score"], 4),
            }
            for r in ranked
        ]
        st.table(rows)
        if st.button("Execute Top Recommended Experiment & Rediscover", type="primary"):
            best = ranked[0]["candidate"]
            st.session_state.oed_cands = [c for c in st.session_state.oed_cands if c.label != best.label]
            res_new = run_simulation("FULL", [best.condition], cfg, sensor_coords=obs_o["sensors"])
            new_id = res_new.outputs[0].current_id.cpu().numpy()[None, :]
            new_ts = res_new.outputs[0].temp_sensors.cpu().numpy()[None, :]
            new_dp = res_new.outputs[0].surface_disp_y.cpu().numpy()[None, :]
            obs_o["conditions"] = list(obs_o["conditions"]) + [best.condition]
            obs_o["obs_id"] = np.concatenate([obs_o["obs_id"], new_id], axis=0)
            obs_o["obs_ts"] = np.concatenate([obs_o["obs_ts"], new_ts], axis=0)
            obs_o["obs_disp"] = np.concatenate([obs_o["obs_disp"], new_dp], axis=0)
            obs_o["train_idx"] = np.arange(len(obs_o["conditions"]))
            rep_new = analyze_identifiability(cfg, obs_o, obs_o["train_idx"])
            st.session_state.oed_hist.append({"experiment": best.label, "condition_number": rep_new.condition_number, "a3_se": rep_new.cramer_rao_se["a3"], "status": rep_new.overall_status})
            st.success(f"Executed `{best.label}` -> Condition Number: {rep_new.condition_number:.2f}, a3 SE: {rep_new.cramer_rao_se['a3']:.4f}")
    else:
        st.info("Candidate pool exhausted.")

    if st.session_state.oed_hist:
        st.subheader("Live Session OED Trajectory")
        st.table(st.session_state.oed_hist)


# --------------------------------------------------------------------------- #
# Page 9: Validation
# --------------------------------------------------------------------------- #
elif page == PAGES[8]:
    st.header("9. Validation, Constraints & Level-3 Real Data Interface")
    if saved_report is not None:
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("3-Level Validation Summary")
            st.json(saved_report["validation"])
            st.subheader("Generalization Summary")
            st.json(saved_report["generalization"])
        with c2:
            st.subheader("Physical Constraints & Decoy Ablation")
            st.json({k: {"admissible_full": v["admissible_full"], "positivity": v["positivity"], "monotonic": v["monotonic_temperature"]} for k, v in saved_report["constraints_ablation"].items()})

    st.divider()
    st.subheader("Level 3: Upload Real SiC MOSFET Measurement CSV")
    up = st.file_uploader("Upload CSV (device_id, condition_id, split, time_s, bias_V, ambient_K, channel, value, unit, sd)", type=["csv"])
    if up is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tf:
            tf.write(up.getvalue())
            tmp_path = tf.name
        st.json(ingest_real_measurements(tmp_path))
