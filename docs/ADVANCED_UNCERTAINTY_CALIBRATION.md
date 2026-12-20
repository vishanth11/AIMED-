# AIMED Phase 3 — Advanced Uncertainty Calibration Report (`ADVANCED_UNCERTAINTY_CALIBRATION.md`)

**Generated:** 2026-12-20
**Primary Evidence:** `results_phase3/reports/phase3_report.json` (`work_package_a_uq`), `results_phase3/plots/reliability_diagram.png`, `results_phase3/plots/coverage_vs_width.png`
**Implementation:** `src/aimed/uncertainty.py`, `src/aimed/data.py`

---

## 1. Benchmark Protocol & Leakage Audit

Prior quick benchmarks used only `n_cal = 2` calibration points over `12` realizations (`52.8%` split-conformal coverage, `UNDER_COVERING`). Phase 3 resolves this through `generate_calibration_dataset` in `src/aimed/data.py` and `run_phase3_calibration_benchmark` in `src/aimed/uncertainty.py`:

- **Grid Construction**: `39` in-distribution operating conditions + `8` strictly held-out OOD operating conditions (`Vds`, `Tamb`, `top_traction_MPa`, `side_mode`).
- **Leakage-Free Partitioning**: Per realization (`n_realizations = 100` independent seeds): `train_idx` has `10` fixed training conditions; `cal_idx` (`20` conditions) and `id_test_idx` (`9` conditions) are sampled from the remaining `29` non-training in-distribution conditions with zero intersection; `ood_test_idx` (`8` conditions) stays strictly separate.
- **Small Calibration Guard**: Verified `split_conformal_prediction_calibration(..., min_cal_size=10)` returns `status = "INSUFFICIENT_CALIBRATION_DATA"` whenever `n_cal < min_cal_size` instead of claiming statistical calibration.

---

## 2. Multi-Level Split Conformal Calibration (`100` Realizations)

Evaluated across `1,800` in-distribution (ID) test observations and `1,600` out-of-distribution (OOD) test observations (`n_cal_conditions = 20` per realization):

### 2.1 Noise Level `1%` (`0.01`)

| Split & Method | Nominal | Empirical Coverage | Wilson 95% CI | Mean Width | Median Width | Acceptance Status |
|---|---|---|---|---|---|---|
| **ID Normalized** | `50%` | `0.7789` | `[0.7591, 0.7975]` | `0.01664` | `0.01662` | — |
| **ID Normalized** | `80%` | `0.9250` | `[0.9119, 0.9363]` | `0.02574` | `0.02580` | — |
| **ID Normalized** | `90%` | `0.9744` | `[0.9661, 0.9808]` | `0.03388` | `0.03333` | `OVER_COVERING` |
| **ID Normalized** | `95%` | `0.9744` | `[0.9661, 0.9808]` | `0.03388` | `0.03333` | — |
| **ID Ordinary** | `50%` | `0.7683` | `[0.7483, 0.7872]` | `0.01648` | — | — |
| **ID Ordinary** | `80%` | `0.9283` | `[0.9155, 0.9394]` | `0.02629` | — | — |
| **ID Ordinary** | `90%` | `0.9794` | `[0.9718, 0.9851]` | `0.03613` | — | — |
| **ID Ordinary** | `95%` | `0.9794` | `[0.9718, 0.9851]` | `0.03613` | — | — |
| **OOD Extrapolation** | `50%` | `0.7950` | `[0.7745, 0.8141]` | `0.07175` | `0.07171` | — |
| **OOD Extrapolation** | `80%` | `0.8713` | `[0.8539, 0.8868]` | `0.11095` | `0.10939` | — |
| **OOD Extrapolation** | `90%` | `0.8763` | `[0.8592, 0.8915]` | `0.14611` | `0.14279` | **`UNDER_COVERING`** |
| **OOD Extrapolation** | `95%` | `0.8763` | `[0.8592, 0.8915]` | `0.14611` | `0.14279` | — |

### 2.2 Noise Level `5%` (`0.05`)

| Split & Method | Nominal | Empirical Coverage | Wilson 95% CI | Mean Width | Acceptance Status |
|---|---|---|---|---|---|
| **ID Normalized** | `50%` / `80%` / `90%` / `95%` | `0.7622` / `0.9200` / `0.9750` / `0.9750` | `90%`: `[0.9667, 0.9813]` | `0.0784` / `0.1206` / `0.1553` / `0.1553` | `OVER_COVERING` |
| **ID Ordinary** | `50%` / `80%` / `90%` / `95%` | `0.7644` / `0.9250` / `0.9750` / `0.9750` | `90%`: `[0.9667, 0.9813]` | `0.0783` / `0.1208` / `0.1553` / `0.1553` | — |
| **OOD Extrapolation** | `50%` / `80%` / `90%` / `95%` | `0.7656` / `0.9131` / `0.9594` / `0.9594` | `90%`: `[0.9486, 0.9680]` | `0.1087` / `0.1673` / `0.2154` / `0.2154` | `OVER_COVERING` |

### 2.3 Cross-Conformal Validation (`4`-Fold ID, `18` Eval Observations)
- `50%`: `0.6667` (`CI=[0.4375, 0.8372]`, width=`0.01445`)
- `80%`: `0.9444` (`CI=[0.7424, 0.9901]`, width=`0.02029`)
- `90%`: `0.9444` (`CI=[0.7424, 0.9901]`, width=`0.02279`)
- `95%`: `1.0000` (`CI=[0.8241, 1.0000]`, width=`0.02851`)

---

## 3. Bootstrap Mode Comparison (`failure_rate = 0.0` Across All Modes)

| Bootstrap Mode | `1` Freq | `theta` Freq | `sigma` Freq | `theta*sigma` Freq | `a1` SD | `a2` SD | `a3` SD |
|---|---|---|---|---|---|---|---|
| `hierarchical` | `1.0` | `1.0` | `1.0` | `1.0` | `0.0789` | `0.0186` | `0.1310` |
| `block` | `1.0` | `1.0` | `1.0` | `1.0` | `0.0889` | `0.0065` | `0.1020` |
| `residual` | `1.0` | `1.0` | `1.0` | `1.0` | `0.1030` | `0.0053` | `0.0699` |
| `parametric` | `1.0` | `1.0` | `1.0` | `0.5` | `0.0365` | `0.0164` | `0.0529` |

---

## 4. Separated Parameter vs Prediction Interval Tables

### Table A: Parameter Intervals (`90%` Nominal — Latent Coupling Coefficients)
True values: `a1 = -0.45`, `a2 = +0.35`, `a3 = -0.12`.

| Parameter | `Student-t 90%` | `Bootstrap Quantile 90%` | `Gaussian 90%` |
|---|---|---|---|
| `a1` | `[-0.6441, -0.2290]` | `[-0.4899, -0.3408]` | `[-0.5663, -0.3068]` |
| `a2` | `[0.3143, 0.4122]` | `[0.3463, 0.3844]` | `[0.3326, 0.3939]` |
| `a3` | `[-0.5424, 0.1469]` | `[-0.3427, -0.0676]` | `[-0.4132, 0.0177]` |

### Table B: Observable Prediction Intervals (`id_test_idx`, `n_eval = 18`)

| Method | `50%` Cov / Width | `80%` Cov / Width | `90%` Cov / Width | `95%` Cov / Width | Width/Signal Ratio (`90%`) |
|---|---|---|---|---|---|
| **Ordinary Split Conformal** | `0.7222` / `0.01580` | `0.9444` / `0.01992` | `0.9444` / `0.02869` | `0.9444` / `0.02869` | `0.0442` |
| **Normalized Split Conformal** | `0.7222` / `0.01661` | `0.8333` / `0.01971` | `0.9444` / `0.02360` | `0.9444` / `0.02360` | **`0.0364`** |
| **Ensemble Gaussian (`90%`)** | — | — | `0.9444` / `0.02348` | — | — |

Normalized split conformal achieves the same `94.44%` coverage as ordinary split conformal at `90%` nominal while reducing mean interval width by **`17.7%`** (`0.02360` vs `0.02869`).

---

## 5. Statistical Acceptance Findings & Visual Artifacts
- Acceptance rules classify **under-covering** whenever the upper/point estimate violates the nominal target band (observed honestly at `1%` noise OOD: `0.8763` < `0.90`, Wilson CI `[0.8592, 0.8915]`), and **over-covering** (`OVER_COVERING`) when conservative condition-grouped conformal exceeds nominal coverage (`0.9744` at `1%` ID).
- Sharpness remains high (`width_to_signal_ratio = 0.0364` at `1%` noise).
- Visual plots generated directly from this run: [reliability_diagram.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/reliability_diagram.png) and [coverage_vs_width.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase3/plots/coverage_vs_width.png).
