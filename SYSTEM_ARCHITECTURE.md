# SYSTEM ARCHITECTURE — AIMED Repository & Pipeline Flow

## 1. Execution Flow
`Model A (FULL)` / `Model B (BASELINE)` $\rightarrow$ `Data Generation (Regime Split + 0–10% Noise)` $\rightarrow$ `AI Discovery (Joint / Hybrid / Staged + STLSQ / PySR + SymPy)` $\rightarrow$ `Identifiability (JVP FIM + True Nonlinear Profiles + Structural Rank)` $\rightarrow$ `Confounding & Hidden-Field Assimilation` $\rightarrow$ `Bootstrap Uncertainty & 6-Decoy Constraints` $\rightarrow$ `Active OED & Closed-Loop Rediscovery` $\rightarrow$ `3-Level Validation & Generalization` $\rightarrow$ `results_final/ & 9-Page Streamlit App`

## 2. Package Layout
- `configs/aimed.yaml`: Physical constants, BCs, planted couplings, and `quick` / `standard` / `full` execution profiles.
- `src/aimed/`:
  - `config.py`, `simulator.py`, `couplings.py`, `models.py`, `data.py`: Physics core, Model A/B interface, regime data generation.
  - `discovery.py`, `pysr_worker.py`, `metrics.py`: Learnable coupling training, subprocess Julia/PySR isolation, STLSQ, SymPy, metrics.
  - `identifiability.py`, `confounding.py`, `hidden_fields.py`, `uncertainty.py`, `constraints.py`: Reliability & physics verification suite.
  - `active_oed.py`, `closed_loop.py`, `validation.py`, `generalization.py`: Active feedback loop, Level 1–3 validation, transfer tests.
  - `plots.py`, `pipeline.py`: End-to-end runner producing `results_final/` (`model_A/`, `model_B/`, `model_comparison/`, `discovery/`, `identifiability/`, `hidden_fields/`, `uncertainty/`, `constraints/`, `active_oed/`, `closed_loop/`, `validation/`, `generalization/`, `plots/`, `reports/`, `logs/`).
- `src/discovery/` & `src/phase2/`: Preserved legacy Phase 1/2 toy implementation.
- `app.py`: 9-page interactive Streamlit + Plotly platform.
