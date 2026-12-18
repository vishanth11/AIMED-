# Phase 2 — Executed synthetic reference results
Seed 57. All results are simulator-only. Percent NRMSE = error normalized by training channel RMS; relative coefficient error is a separate metric. The fixed seed, small replicate counts and shared simulator mean no population-level significance or real-device validation is claimed.

## 1. Structural and practical identifiability
Exact symbolic elimination: passive rank **2/3**, independently excited stress rank **3/3**, determinant g**2. The passive symmetry is beta -> beta+k*delta, eta -> eta+delta. Carrier and mobility amplitudes remain product-confounded.

| Observation | Noise | FIM condition | Max relative SE | Actual success (<5%) | Tangent success |
| --- | --- | --- | --- | --- | --- |
| I none | 0.100% | 92.44 | 2.047% | 100.000% | 100.000% |
| ITU hot | 0.100% | 72.86 | 1.099% | 100.000% | 100.000% |
| ITU sink | 0.100% | 46.76 | 1.161% | 100.000% | 100.000% |
| I none | 1.000% | 92.44 | 20.470% | 25.000% | 25.000% |
| ITU hot | 1.000% | 72.86 | 10.994% | 25.000% | 25.000% |
| ITU sink | 1.000% | 46.76 | 11.610% | 25.000% | 25.000% |
| I none | 5.000% | 92.44 | 102.350% | 0.000% | 0.000% |
| ITU hot | 5.000% | 72.86 | 54.968% | 25.000% | 25.000% |
| ITU sink | 5.000% | 46.76 | 58.049% | 0.000% | 0.000% |

Four actual repeats per selected design. The full 57-row map is in report.json. Identifiability depends on sensing and operating conditions. Local predictions agree with these nonlinear fits; finite FIM rank does not guarantee symbolic uniqueness.

| Channels | Coefficient | Estimate | 95% profile interval | Width |
| --- | --- | --- | --- | --- |
| I | beta | -0.444 | [-0.48232, -0.40557] | 0.07675 |
| I | eta | 0.3776 | [0.23787, 0.51827] | 0.2804 |
| ITU | beta | -0.4505 | [-0.47124, -0.42975] | 0.04149 |
| ITU | eta | 0.357 | [0.27996, 0.43426] | 0.1543 |

### Phase 1 comparison
| Noise | Conditions | FIM max relative SE | Phase 1 exact support | Phase 1 closure relative RMSE |
| --- | --- | --- | --- | --- |
| 0.100% | 22 | 0.704% | True | 0.008% |
| 1.000% | 22 | 7.039% | True | 0.076% |
| 5.000% | 22 | 35.195% | False | 0.557% |
| 0.100% | 6 | 2.393% | True | 0.084% |
| 0.100% | 12 | 1.125% | True | 0.051% |
| 0.100% | 22 | 0.704% | True | 0.008% |

## 2. Hidden fields
| Model | Learned expression | Operations | Observed NRMSE | Four-parameter rank |
| --- | --- | --- | --- | --- |
| direct_stress_carrier | 0.3408375923*sigma - 0.451481647*theta + 1.000270375 | 4 | 1.002% | 4 |
| latent_stress_known_carrier | 0.4044768685*sigma - 0.4401194055*theta + 1.000791297 | 4 | 1.038% | 3 |
| stress_omitted | 1.004560426 - 0.5453788471*theta | 2 | 1.154% | 3 |
| unobserved_carrier_alternate_scale | 0.3370763809*sigma - 0.366764549*theta + 0.8339922687 | 4 | 1.038% | — |
| stress_omitted_5pct_noise | ((1.045057622 - 0.5778961709*theta)*(theta + 1) - 0.03701049079)/(theta + 1) | 7 | 4.671% | — |

Exact reciprocal mobility/carrier scaling leaves partial observations unchanged to 6.22e-15; direct carrier observation changes by 0.2083. At 1% noise, omitted stress yields a simpler wrong expression; at 5%, it yields a rational seven-operation expression, spuriously more complex than the true four-operation law. Complexity is not a valid sole diagnostic.

## 3. Confounding and intervention
| Design | Mechanism | eta | contact slope | BIC | Train NRMSE | Held-out NRMSE |
| --- | --- | --- | --- | --- | --- | --- |
| passive | stress | 0.3716 | 0 | 51.53 | 0.996% | 0.246% |
| passive | contact | 0 | 0.804 | 51.43 | 0.995% | 3.270% |
| passive | joint | 0.1531 | 0.4783 | 55.25 | 0.995% | 1.874% |
| intervention | stress | 0.365 | 0 | 107.7 | 0.926% | 0.171% |
| intervention | contact | 0 | 0.8233 | 1352 | 3.351% | 3.274% |
| intervention | joint | 0.3611 | 0.02845 | 112 | 0.924% | 0.187% |

Passive contact and stress models fit nearly identically; the contact model has marginally lower BIC in this seed. With controlled bending/package/ambient interventions, the correct stress model is clearly favored. Joint condition number improves from 41.64 to 4.811. Known beta and ideal interventions are assumptions.

## 4. Physics and ablation
| Candidate | Observation NRMSE | All constraints | Omitted check permitting candidate |
| --- | --- | --- | --- |
| truth | 0.000% | True | all |
| units_decoy | 0.000% | False | units |
| energy_decoy | 0.031% | False | energy |
| entropy_decoy | 0.000% | False | entropy |
| monotonic_decoy | 0.000% | False | monotonic_temperature |
| limit_decoy | 0.333% | False | reference_limit |

All decoys are fitted closely; only admissible true candidate passes every check. This is an admissibility demonstration, not discovery-oracle selection. Onsager matrix test is separate and not applicable to the scalar device closure.

| Neural soft prior | Reference multiplier | Minimum f | Maximum d f/d theta | Sensor NRMSE |
| --- | --- | --- | --- | --- |
| False | 1.008 | 0.3953 | -0.3501 | 0.939% |
| True | 1 | 0.4493 | -0.2431 | 0.998% |

## 5. Uncertainty and coverage
| Nominal | beta aware | eta aware | beta fixed nuisance | eta fixed nuisance | Coupling pointwise |
| --- | --- | --- | --- | --- | --- |
| 50.000% | 45.833% | 62.500% | 4.167% | 4.167% | 52.199% |
| 80.000% | 83.333% | 75.000% | 4.167% | 8.333% | 80.556% |
| 90.000% | 91.667% | 95.833% | 4.167% | 8.333% | 91.204% |
| 95.000% | 100.000% | 95.833% | 4.167% | 20.833% | 97.338% |

24 independent nonlinear datasets; approximate conditional Gaussian posterior, marginal intervals. Wilson intervals in report.json. Near nominal coverage in this benchmark is exploratory; fixed nuisance model is strongly undercovered. Neural ensemble spread below is not a calibrated credible interval.

## 6. Methods and warning
| Method | Expression / estimator | Held-out NRMSE |
| --- | --- | --- |
| Neural | embedded random-feature NN | 0.031% |
| PySINDy | 0.3417837835*sigma - 0.4574225308*theta + 1.000971603 | 0.031% |
| PySR | 0.3417843*sigma - 0.45742244*theta + 1.0009716 | 0.031% |

Mean ensemble pointwise SD 0.04473; max relative profile width 0.4409; method disagreement RMSE 0.000247; combined warning **0.988** (heuristic). Ensemble coefficient SD [amplitude,beta,eta] = [0.02759, 0.10388, 0.3858]. Despite closely agreeing symbolic algorithms, broad nuisance-conditioned ensemble spread warns against unique identification.

## 7. Optimal design
Noise 0.5%; target maximum relative coefficient error <5%. Four actual fits per size and 24 tangent simulations. First ≥75% success is unstable at four repeats; also report first tested size sustaining ≥75% at all later tested sizes.

| Policy | First actual target | Sustained actual target | First tangent target | Median actual error at 4 | Median actual error at 18 |
| --- | --- | --- | --- | --- | --- |
| D-optimal | 2 | 2 | 2 | 1.560% | 1.464% |
| random | 2 | 12 | 18 | 8.122% | 3.975% |
| grid | 18 | 18 | 18 | 6.152% | 2.920% |

Lucky random draws reach the first target early but do not sustain it. D-optimal performance is promising; no universal sample-efficiency guarantee.

## 8. Aging regime and automatic update
Threshold 5.497; independent null alarm 8.000% on 100 sequences. Principal planted shift: 21/24 detected after change, 3 false prechange alarms, 0 misses.

| Shift fraction | Detections | Missed | Prechange alarms | Median detected delay |
| --- | --- | --- | --- | --- |
| 0.15 | 23 | 1 | 0 | 10.0 |
| 0.35 | 24 | 0 | 0 | 2.0 |
| 0.65 | 24 | 0 | 0 | 1.0 |
| 1.0 | 23 | 0 | 1 | 0.0 |

Six update trials: median passive max coefficient error 77.409%; after eight independent intervention acquisitions 4.629%. Old held-out prediction NRMSE 2.366%; median updated 0.087%. Fast alarm is not sufficient for accurate coefficient update.

## 9. Synthetic real-protocol rehearsal
| Model | Held-out NRMSE |
| --- | --- |
| unmodified | 14.833% |
| calibrated_constant | 18.349% |
| fitted_constant | 11.802% |
| discovered_affine | 0.444% |
| plain_discrete_sindy | 35.034% |

Calibrated nuisance [0.011898389677467211, 1.0242237618083854, 0.03366644555475021]; estimate beta/eta [-0.42710519662313645, 0.45508027823948366]. Good prediction despite biased eta motivates identifiability-aware reporting. Real measurements have not been supplied. Plain SINDy receives first test observation as initialization only.

## 10. Supported claims and limitations
Supports: numerical verification, exact symmetry for the stated lumped reduction, local distributed sensitivity/profile analysis, practical ambiguity under latent states, synthetic intervention discrimination, conditional constraint rejection, approximate nuisance-aware calibration and illustrative active-design/aging adaptation. Does not establish global PDE identifiability, universal mobility monotonicity, real causality, calibrated industrial devices, statistically definitive sample efficiency, or publication-first novelty. See README and prospective protocol.
