# AIMED Phase 3 — Research Benchmark Registry (`RESEARCH_BENCHMARK_REGISTRY.md`)

**Generated:** 2026-12-20
**Backend Endpoint:** `GET /api/v1/research/phase3` (`backend/research_routes.py`)
**Runner Module:** `src/aimed/device_validation.py` (`run_phase3_research_suite`)

---

## 1. Benchmark Profile Matrix (Historical Preserved + Phase 3 Added)

| Profile / Directory | Artifact Path | Purpose | Mesh / Budget | Status |
|---|---|---|---|---|
| **Standard Historical (`results_final/`)** | `results_final/reports/final_report.json` | Standard Phase 2 / Model A vs B benchmark | `9x9`, full suite | **Preserved untouched** |
| **Quick Verification (`results_quick_run/`)** | `results_quick_run/reports/final_report.json` | Fast UI & smoke validation (`n_cal=2` baseline) | `7x7`, quick budget | **Preserved untouched** |
| **Phase 3 Research (`results_phase3/`)** | `results_phase3/reports/phase3_report.json` | 100-realization conformal, 6-level noise sweep, sensor sparsity, OED D/A/E, Level-3 gate, device alignment | `7x7`, `100` conformal realizations (`1880.92s`) | **Executed & Verified** |
| **Phase 3 PySR Stability (`results_phase3/`)** | `results_phase3/reports/pysr_stability.json` | Multi-seed (`11, 22, 33`) symbolic stability (`pysr 2.7.3`, `juliacall 0.9.36`) | `niterations=12`, complexity-penalized | **Executed & Verified** |

---

## 2. Environment & Reproducibility Metadata (`phase3_report.json` & `pysr_stability.json`)

- **Python**: `3.12.10` (`.venv`)
- **PyTorch**: `2.15.0+cpu`
- **PySR / JuliaCall**: `pysr 2.7.3`, `juliacall 0.9.36` (`Julia 1.11.9`)
- **Master Seed**: `42` (PySR seeds `11, 22, 33`)
- **Generated Visual Artifacts**:
  - [reliability_diagram.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/reliability_diagram.png)
  - [coverage_vs_width.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/coverage_vs_width.png)
  - [discovery_noise_robustness.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/discovery_noise_robustness.png)

---

## 3. Exact Re-Run Command

```powershell
.\.venv\Scripts\python.exe -c "from aimed.device_validation import run_phase3_research_suite; run_phase3_research_suite(output_dir='results_phase3', profile='research', include_pysr=False)"
```
