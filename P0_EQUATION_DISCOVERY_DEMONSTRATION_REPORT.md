# AIMED equation discovery and identifiability demonstration

## Research question

Can a fitting procedure distinguish a true coupling from another equation that predicts the available observations equally well? This live benchmark isolates constitutive inference using a direct noisy dimensionless mobility proxy. The reference is a planted synthetic relationship, `μ/μ₀ = 1 − 0.45θ + 0.35s − 0.12θs`, with `θ = (T−T₀)/T₀` and `s = σh/σ₀`. The existing PDE-based Model A, Model B, AI_DISCOVERED, joint, hybrid and staged benchmarks remain separately available through the saved Research view.

## Methods

The default has 96 training, 64 selection and 80 independent held-out observations, seed 42, maximum θ 0.45, maximum absolute s 0.8 and noise standard deviation 0.006. The generator gives the fitter two observed inputs and a scalar response with known noise metadata. The fitter imports no generator or reference coefficients. It finalizes selection before the evaluator accesses hidden coefficients and the independent holdout. Training, selection and test streams use separate seeded generators. In the confounded scenarios, validation shares the restricted observational geometry and test inputs vary independently, exposing the generalization failure.

The [observation-only snapshot](results_p0/observations.json) and [evaluation-only reference](results_p0/reference.json) are stored separately. Run reports combine their results after selection for review.

The candidate library contains dimensionless constants, linear factors, interaction and quadratics. The application reuses NumPy STLSQ, optionally PySINDy or isolated PySR, and SymPy for expressions. Each admissible candidate is refit to training observations, and ranked by selection MSE plus 2σ² per term divided by selection count. Sampled positivity over the declared rectangular domain is a necessary check for the mobility multiplier. PySR may propose an expression outside the selected polynomial library, which is recorded and excluded. The live benchmark does not use its independent test data to select or refit a model.

Analytical sensitivities are the columns of the polynomial basis. Central finite differences verify the Jacobian. For the core model, the weighted design is `J/σ` and its singular values define unregularized rank using a relative tolerance of 10⁻¹⁰. The UI displays both the core and selected library diagnostic. A ridge of 10⁻⁸ times the largest Fisher eigenvalue is reported separately. The physical candidate gate requires core rank 4, Fisher condition at most 10⁵ and 95% profile half-width below 0.15 for each non-intercept coefficient, conditional on the benchmark Gaussian response-noise model. The profile thresholds use χ² with one degree of freedom and known σ. Zero synthetic noise uses a 10⁻⁶ numerical floor. Profile estimates for weak cases are withheld as recovered coefficients. Linear combinations in a singular design are distinguishable only if they are orthogonal to its null space.

## Computed results

| Scenario | Core rank | Unregularized Fisher condition | Training RMSE | Independent held-out RMSE |
| --- | ---: | ---: | ---: | ---: |
| Independent | 4/4 | 389.66 | 0.00593 | 0.00660 |
| Perfectly confounded | 3/4 | Singular | 0.00575 | 0.22969 |
| Nearly confounded | 4/4 | 130,528.02 | 0.00522 | 0.02112 |
| Insufficient | 3/4 | Singular | <10⁻¹⁵ | 0.11669 |
| Elevated noise | 4/4 | 389.66 | 0.03956 | 0.04397 |
| Misspecified additive library | 4/4 | 59,599.39 | 0.00593 | 0.01276 |

The independent run recovered the exact planted term support, with mean absolute coefficient error 0.00237 across the six library entries and relative equation RMS error 0.130% on independent inputs. The interaction estimate is −0.11010 compared with planted −0.12, an 8.25% relative coefficient error. The independent additive alternative had 0.01046 held-out RMSE and the interaction had 0.00660. In the near-confounded case the additive alternative actually performed better on the test set, 0.01771 versus 0.02112 for the selection winner. That test comparison did not influence model selection. [Coefficient CSV](results_p0/coefficient_recovery.csv)

For perfect confounding `s=2θ`, the linear effect reduces to `(a₁+2a₂)θ`. The interaction reduces to `2a₃θ²` and is also aliased with a freely adjustable temperature-square term in the larger library. The fitted combined linear slope is 0.21621. The UI shows representatives (0.21621, 0) and (−0.18379, 0.20) with identical computed training predictions. For near confounding the stress coefficient standard error increases from 0.00302 to 0.09063 despite the core rank being four. Repeated sampling along the exact line preserves the null direction.

The 48 deterministic stability runs span three designs, two training counts, and eight seeds per combination, with independent observations for each seed. The selected four-term support appeared in 14/16 independent, 11/16 nearly confounded, and 5/16 elevated-noise fits. The practical gate passed 16/16, 0/16, and 7/16, respectively. These are conditional benchmark frequencies. [Stability and six-scenario evidence](results_p0/identifiability_comparison.json)

## Intervention

The Design Lab's existing D-optimal candidate scorer was applied sequentially to the current synthetic observations. Twenty-four simulated observations were generated at the chosen settings. A fresh independent selection block supported re-selection. The independent test observations were kept fixed for evaluation. The core rank rose from **3/4 to 4/4**, with final condition **165.42**. Held-out RMSE fell from **0.22969 to 0.00630**, and exact support was recovered after the intervention. [Before and after](results_p0/before_after.json) · [Computed Fisher heatmap](results_p0/fim_heatmap.png)

## Presentation sequence

1. Open `/#/identifiability-lab` and run **Independent temperature and stress**. Reveal the synthetic reference after the candidate appears. Use the coefficient table to show the difference between support recovery and coefficient accuracy.
2. Run **Perfect confounding**. Expand the two representative coefficient pairs, show the unresolved status and explain the singular Fisher matrix despite low training error.
3. Use **Compare observation designs** to contrast independent, confounded and nearly confounded inputs. Point out that the nearly confounded case passes rank but fails practical identification.
4. From the confounded run, select **Design additional experiment**. Show the selected conditions, the change in rank and the improvement on the fixed held-out observations. Use **Presentation mode** for the closing comparison.

The benchmark uses synthetic direct observations. Inferring constitutive parameters from terminal electrical signals and reconstructed stress adds sensor noise, nuisance mechanisms and model uncertainty beyond this benchmark. Neither a full-rank FIM nor a good prediction establishes a new 4H-SiC law.

## Reproduction

Set `PYTHONPATH=src` and run `python -m aimed.p0_evidence` from the root. For PySINDy and PySR use the project's optional symbolic dependencies. Run `python -m pytest tests -q` for the Python suite. Start Uvicorn at port 8000 and Vite at port 5173, or use `.\start-aimed.ps1`. From `aimed-frontend`, run `npm.cmd run build`, `npm.cmd test`, and `node tests/p0.mjs`. Set `PHASE5_IN_PROCESS=1` to run the existing Phase 5 browser suite against the production build.

The live API is `GET /api/v1/research/p0/scenarios`, `POST /api/v1/research/p0/run`, and `POST /api/v1/research/p0/intervention`. Responses include dataset and run fingerprints, configuration, algorithm, seed, provenance, and diagnostics. No database migration is needed. Existing historical runs are preserved.

## Implementation and verification

- Scientific modules are `src/aimed/p0_fixture.py`, `src/aimed/p0_discovery.py`, and `src/aimed/p0_evidence.py`. The orchestration lives in `backend/p0_routes.py` and is registered in `backend/app.py`.
- The frontend adds `aimed-frontend/src/DiscoveryLab.tsx`, with navigation and styling changes in the existing shell, Research view and stylesheet. Tests are `tests/test_p0_discovery.py` and `aimed-frontend/tests/p0.mjs`.
- Baseline model and identifiability checks passed 9 of 9. The six P0 scientific/API tests, three P0 live browser scenarios, 14 legacy browser scenarios, and five thermal/design browser scenarios passed. The production build succeeded. PySINDy 2.1.0 selected the interaction on the default data. PySR 2.7.3 ran through its isolated worker and proposed an out-of-library expression. The admissible structured interaction candidate won the comparison.
