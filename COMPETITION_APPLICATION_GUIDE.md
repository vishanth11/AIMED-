# COMPETITION APPLICATION GUIDE — Interactive 9-Page Streamlit Platform

## 1. Launching the Application
```powershell
.\.venv\Scripts\streamlit.exe run app.py
```
If `results_final/reports/final_report.json` exists, Pages 1, 7, and 9 load the verified benchmark summary automatically without launching heavy computation on startup. All interactive buttons on Pages 2–9 execute live Python modules on demand.

## 2. Page-by-Page Guide (`app.py`)
1. **1. Project Introduction**: AIMED overview, physical coupling graph (`COUPLING_GRAPH`), and verified benchmark snapshot.
2. **2. Simulation Controls**: Select Model A (`FULL`) or Model B variants (`BASELINE`, `TEMPERATURE_ONLY`, `STRESS_ONLY`, `NO_INTERACTION`, `CONSTANT_PROPERTY`), $V_{\text{ds}}$, $V_{\text{gs}}$, $T_{\text{amb}}$, end time, mechanical side mode/traction, sensor layout, grid size, and execution profile (`quick`/`standard`/`full`).
3. **3. Physical Visualization**: Interactive Plotly 2D heatmaps for $T$ (K), $\phi$, $|J|$, $Q_J$, $\|u\|$, and $\sigma_h$ (MPa), plus transient drain current $I_d(t)$.
4. **4. Model A vs Model B**: Runs `compare_model_a_vs_b` live, displaying active/omitted couplings, field discrepancies, and overlaid $I_d(t)$ trajectories.
5. **5. AI Equation Discovery**: Runs `discover_coupling` live for `joint`, `hybrid`, or `staged` with optional subprocess `PySR`, reporting SymPy expressions, precision/recall, and unseen NRMSE.
6. **6. Identifiability**: Runs `analyze_identifiability` live with optional mechanical interventions and true nonlinear profile likelihoods, displaying FIM heatmap, condition number, $\Delta\chi^2$ curves, and `"insufficient information"` warnings.
7. **7. Uncertainty**: Runs live bootstrap ensemble (`run_bootstrap_ensemble`) and displays saved multi-trial calibration results.
8. **8. Active Experiment Design**: Ranks candidate experiments live from passive data and lets the user click **"Execute Top Recommended Experiment & Rediscover"** to append Model A data and track live FIM conditioning & `a3` SE improvement.
9. **9. Validation**: Displays Level 1–3 validation, generalization metrics, 6-decoy constraint ablation, and a Level-3 real-device CSV uploader/validator (`ingest_real_measurements`).
