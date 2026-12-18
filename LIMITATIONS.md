# LIMITATIONS — Honest Scope, Failure Modes & Claim Boundaries

## 1. Physical & Mathematical Limitations
1. **Reduced 2D MOSFET Physics**: Electrical model solves nonlinear drift-conduction $-\nabla\cdot(\sigma_{\text{eff}}\nabla\phi)=0$ with velocity saturation and a gate-overdrive channel proxy while computing implied Poisson space-charge $-\nabla\cdot(\varepsilon_r\nabla\phi)$ post-step; it is **not** a 2-carrier electron-hole Gummel/Newton TCAD simulator with gate-oxide trap dynamics or avalanche breakdown.
2. **Isotropic Linear Thermo-Elasticity**: Uses isotropic 4H-SiC ($E=410\,\text{GPa}, \nu=0.19$) plane strain; crystal anisotropy and package solder/wirebond plasticity are omitted.
3. **Synthetic Planted Couplings**: Coefficients $a_1=-0.45, a_2=0.35, a_3=-0.12$ are illustrative benchmark values, not measured 4H-SiC material constants.

## 2. Algorithmic & Statistical Limitations
1. **Local Sensitivity vs. Global Identifiability**: JVP/FIM evaluates local identifiability around an estimate; finite rank does not prove global symbolic uniqueness.
2. **Small-Sample Bootstrap Calibration**: Even at `standard` profile (`12` trials $\times$ `5` ensemble members), raw empirical quantile 90% coverage was `50.0%–58.3%` (`66.7%–83.3%` Gaussian), demonstrating undercoverage for small $M=5$ bootstrap ensembles. Full `25 x 8` calibration (`full` profile) requires ~2 hours on CPU-only hardware (`torch 2.15.0+cpu`, no CUDA).
3. **Interaction Term `a3` Precision**: Across all discovery runs at 1% noise, `a1` and `a2` are recovered accurately (`1.1%–5.9%` relative error for `joint`), whereas the weak cross-term `a3 = -0.12` remains sensitive (`35.2%` error in `joint`; `58%` in 4-sensor hidden-field assimilation).
4. **Constraints Split**: Positivity is enforced architecturally (`softplus`), while monotonicity/Robin flux are soft penalties and continuity/force equilibrium/limiting checks are evaluated post-hoc.

## 3. Experimental & Claim Boundaries
- **Supported Claims**: End-to-end differentiable 2D discovery (`joint`/`hybrid`/`staged`, STLSQ + subprocess PySR), forward-mode JVP + true nonlinear profile identifiability gating (`insufficient information`), 3-way confounding separation, 6-decoy constraint ablation, closed-loop OED conditioning/SE improvement, Level-2 independent 3-physics solver validation (`0.55%` NRMSE), and OOD generalization (`0.43%–3.84%` vs. Model B `24.6%–232.1%`).
- **Unsupported Claims**: Real-device 4H-SiC MOSFET hardware validation (`real_data_validated: False`), universal novelty claims over FEML or PI-SGA, or industrial 3D TCAD equivalence.
