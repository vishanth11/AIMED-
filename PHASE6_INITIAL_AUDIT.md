# Phase 6 initial audit

The opening worktree contains the Phase 5 lab implementation. Review covered the Phase 1 reference output, legacy Phase 2 solver, AIMED completion and correction reports, Phase 3–5 research and verification reports, dataset registry, YAML configurations, theory and experimental protocols, scientific modules and the React/Starlette/SQLite integration.

| Layer | Observed capability | Evidence boundary |
| --- | --- | --- |
| Solver | Differentiable PyTorch drift conduction, Joule heat and 2D elasticity, Model A, baseline ablations, discovered-law evaluation, and independent SciPy implementation | Reduced unit cell with approximate material laws and benchmark boundaries |
| Discovery | Joint, hybrid and staged fitting, sparse extraction, optional PySR worker, SymPy expressions | Optional symbolic dependencies missing in active interpreter. Synthetic recovery evidence only |
| Identifiability and UQ | Sensitivities, FIM, profiles, confounding, sparse-field inverse checks, bootstrap, conformal and OOD routines | No independently excited thermo-mechanical real sample group found |
| Public measurements | Three downloaded archives with local adapters for static characteristics, module mission profile and switching data | Confirm original file provenance, observable and split before using metrics |
| Thermal Lab | Actual stored solver fields with model comparison and heating/cooling | No co-registered experimental 2D field |
| Design Lab | Human-approved transitions, append-only SQLite event history, CSV upload, re-fit and reports | Normalized stress/temperature inputs, operator-attested sensor review, synthetic demonstration |
| Mechanics | In-plane solve and derived out-of-plane normal component, uncertainty and DIC transforms | Restricted orientation and kinematics require an explicit 3D constitutive path for general axes |
| Thermal hierarchy | Existing 1RC and two-state comparisons | Historical model selection scores the test segment, and neighboring residuals are dependent |

Baseline TypeScript/Vite build passed. The legacy browser test without services exited with connection refused. After services started it passed 14 scenarios. The Python baseline had 81 passes and one PySR environment failure out of 82 cases. Previous Phase 5 baseline logged 76/77 with PySR unavailable. Phase 6 prioritizes immutable evidence, split-correct public re-evaluation, point registration, tensor verification and multi-round synthetic comparisons.
