# AIMED Phase 4 — Out-of-Distribution Generalization Validation Report (`OOD_GENERALIZATION_VALIDATION.md`)

**Generated:** 2026-12-20
**Evidence Source:** `results_phase4/reports/phase4_report.json` (`ood_generalization`), [ood_regime_shift_coverage.png](file:///e:/PROJECTS/semiconductor_coupling_phase2/results_phase4/plots/ood_regime_shift_coverage.png)
**Implementation:** `src/aimed/external_validation.py` (`evaluate_external_ood`)

---

## 1. Multi-Signal OOD Detector & Abstention Policy

Instead of relying on a single scalar distance threshold, AIMED combines three corroborated signals:
1. **Explicit Domain Bound Check:** Operating temperature, voltage class, or unseen manufacturer outside calibration domain.
2. **Mahalanobis Feature Distance:** Standardized Mahalanobis norm exceeding `1.35x–1.5x` the `95th` training percentile (or `> 2.5x–3.0x` extreme excursion).
3. **Ensemble Standard Deviation:** Bootstrap disagreement exceeding training-distribution spread.

Whenever corroboration flags a regime (`status = OUT_OF_DISTRIBUTION`), AIMED marks predictions extrapolative and sets **`conformal_guarantee_claimed = False`** without peeking at test residuals to retune conformal quantiles.

---

## 2. Empirical Distribution Shift Across Real Public Benchmarks

### Benchmark 1: Static Conductance Temperature Shift (`zenodo_7238382`, Calibration `[25, 130] °C`)

| Regime | $n$ | RMSE | NRMSE | Empirical 90% Cov (Wilson CI) | OOD Flagged Fraction | Detector Status | Guarantee Claimed |
|---|---|---|---|---|---|---|---|
| **ID (`25–130 °C`)** | `13` | `0.0040` | `0.0172` | **`100.0%`** `[0.772, 1.000]` | `0.0%` | `IN_DISTRIBUTION` | `True` |
| **Near Shift (`130–175 °C`)** | `18` | `0.0123` | `0.1013` | `55.6%` `[0.337, 0.754]` | `66.7%` | **`OUT_OF_DISTRIBUTION`** | **`False`** |
| **Cold OOD (`-48.7 to 25 °C`)** | `28` | `0.0799` | `1.7719` | **`3.6%`** `[0.006, 0.177]` | **`89.3%`** | **`OUT_OF_DISTRIBUTION`** | **`False`** |

- **OOD Detector Precision / Recall (ID vs Cold OOD):** `Precision = 1.000` (`0` false positives), `Recall = 0.893` (`25/28` caught).
- **Domain-Specific Cold Recalibration:** Fitting & calibrating strictly inside the cold regime restores coverage to **`88.9%`** (`RMSE = 0.0064`), confirming quantitatively that conformal calibration does NOT transfer across cold freeze-out vs warm phonon regimes (`Vth` shift `3.08 V -> 2.26 V`).

### Benchmark 2: Commercial Manufacturer & Voltage-Class Shift (`zenodo_24149337`, 45 Devices + 3.3 kV Lab DPT)

| Regime | $n$ | RMSE ($\log E_{\text{tot}}$) | Rel RMSE | Empirical 90% Cov (Wilson CI) | OOD Flagged | Detector Status |
|---|---|---|---|---|---|---|
| **ID (`4` Mfrs, `600–1700 V`)** | `58` | `0.343` | `5.8%` | **`89.7%`** `[0.792, 0.952]` | `0.0%` | `IN_DISTRIBUTION` |
| **Held-Out Mfrs (`Wolfspeed`, `GeneSiC`)** | `46` | `0.513` | `8.2%` | `78.3%` `[0.644, 0.877]` | `15.2%` | `IN_DISTRIBUTION` (partial overlap warning) |
| **Extreme OOD (`3.3 kV` NC State Lab DPT)** | `27` | `2.220` | `29.5%` | `66.7%` `[0.478, 0.814]` | **`100.0%`** | **`OUT_OF_DISTRIBUTION`** (`conformal_guarantee_claimed = False`) |

---

## 3. Critical Research Observation

Even when vendor features (`VDD`, `ID`, `Tj`) fall numerically inside the training convex hull (such as `Wolfspeed`/`GeneSiC` 1200 V devices), hidden process differences lower coverage from `89.7% -> 78.3%`. By contrast, explicit voltage-class shifts (`3300 V` vs `600–1700 V`) and sub-zero temperatures (`< 25 °C`) are caught reliably (`89.3%–100%` OOD detection) so AIMED abstains before misreporting calibrated uncertainty.
