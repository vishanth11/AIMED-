# Semiconductor Coupling — Phase 1, Phase 2, and AIMED

Reproducible synthetic benchmark and research platform for **AIMED (Active Identifiability-Aware Multi-Physics Equation Discovery)** in a reduced 2D 4H-SiC vertical power MOSFET, alongside the preserved legacy Phase 1 and Phase 2 tracks.

> **Honesty & Scope Note:** AIMED is a working research prototype—not an established or universally novel algorithm over FEML, PI-SGA, or SiC electro-thermo-mechanical literature. Level 1 and Level 2 use synthetic/independent numerical solvers; **Level 3 real-device validation is not claimed** (`real_data_validated: False` until real SiC MOSFET CSV measurements are supplied).

---

## Setup & Commands

```powershell
# 1. Create and activate Python 3.12 virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install all dependencies (PyTorch, PySINDy, PySR, Streamlit, Plotly, dev)
python -m pip install -e ".[symbolic,ml,dev,app]"

# 3. Run the complete 47-test verification suite
python -m unittest discover -s tests -v

# 4. Run Model A (FULL) or Model B (BASELINE) independently
python -c "from aimed import load_config, apply_profile, run_simulation; cfg=apply_profile(load_config(), 'standard'); print(run_simulation('FULL', None, cfg).outputs[0].current_id)"
python -c "from aimed import load_config, apply_profile, run_simulation; cfg=apply_profile(load_config(), 'standard'); print(run_simulation('BASELINE', None, cfg).outputs[0].current_id)"

# 5. Run strict fair Model A vs Model B comparison
python -c "from aimed import load_config, apply_profile, compare_model_a_vs_b; cfg=apply_profile(load_config(), 'standard'); print(compare_model_a_vs_b(cfg, 'BASELINE')['discrepancy_b_vs_a'])"

# 6. Run the complete AIMED pipeline (profiles: quick | standard | full)
python -m aimed.pipeline --profile standard --output results_final --pysr

# 7. Launch the interactive 9-page Streamlit + Plotly competition demo
streamlit run app.py
```

---

## Key Documentation
- [AIMED_FINAL_COMPLETION_REPORT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/AIMED_FINAL_COMPLETION_REPORT.md) — Complete final audit, verified metrics, and completion matrix
- [MODEL_A_DOCUMENTATION.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/MODEL_A_DOCUMENTATION.md) & [MODEL_B_DOCUMENTATION.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/MODEL_B_DOCUMENTATION.md) & [MODEL_COMPARISON_REPORT.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/MODEL_COMPARISON_REPORT.md)
- [MATHEMATICAL_FOUNDATION.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/MATHEMATICAL_FOUNDATION.md) & [SYSTEM_ARCHITECTURE.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/SYSTEM_ARCHITECTURE.md)
- [AI_DISCOVERY_METHODOLOGY.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/AI_DISCOVERY_METHODOLOGY.md) & [IDENTIFIABILITY_AND_UQ.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/IDENTIFIABILITY_AND_UQ.md)
- [ACTIVE_EXPERIMENT_DESIGN.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/ACTIVE_EXPERIMENT_DESIGN.md) & [VALIDATION_PROTOCOL.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/VALIDATION_PROTOCOL.md)
- [LIMITATIONS.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/LIMITATIONS.md) & [COMPETITION_APPLICATION_GUIDE.md](file:///e:/PROJECTS/semiconductor_coupling_phase2/COMPETITION_APPLICATION_GUIDE.md)

*(Legacy Phase 1/2 entrypoints remain preserved: `python -m discovery.pipeline` and `python -m phase2.pipeline --pysr`.)*
