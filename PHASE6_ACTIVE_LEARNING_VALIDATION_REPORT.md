# Phase 6 multi-round active learning

Benchmark completed 40 paired synthetic trials at 12 rounds per policy. Each starts with six confounded observations, then selects without replacement from a 25-point temperature/stress factorial grid. Twenty trials use response noise standard deviation 0.008, and twenty use 0.025. Policies share the initial data and seed-indexed potential outcomes. The grid baseline begins with corners. The adaptive policies reuse the Design Lab's scoring. The planted hypothesis is known and all bounds are synthetic.

| Policy | Low / high noise mean coefficient RMSE | Median final FIM condition low / high | Low / high BIC planted-support recovery | Median rounds to condition ≤5000 |
| --- | --- | --- | --- | --- |
| Random | 0.0442 / 0.0788 | 1081 / 984 | 90% / 40% | 4.5 |
| Grid | 0.0231 / 0.0679 | 545 / 545 | 100% / 55% | 3 |
| D | 0.0199 / 0.0625 | 381 / 381 | 100% / 90% | 2 |
| A | 0.0209 / 0.0763 | 381 / 381 | 100% / 75% | 2 |
| E | 0.0234 / 0.0532 | 381 / 381 | 100% / 80% | 2 |
| Discrimination | 0.0166 / 0.0702 | 413 / 413 | 100% / 100% | 2 |

High-noise E-optimal coefficient RMSE has trial bootstrap 95% interval 0.0428–0.0654. Discrimination's high-noise interval is 0.0527–0.0906. At high noise, practical identifiability was 35% for E, 75% for D and 80% for discrimination despite all reaching the information threshold. The trial-level profiles and bootstrap intervals are in [the validation JSON](results_phase6/validation.json). The experiment order and planted model favor orthogonal excitations, which bounds the policy comparison to this benchmark.

The existing Design Lab still requires operator approval and validated uploads. Its campaign events retain baseline, recommendation, reference to approval procedure, upload, comparison, and reanalysis. The browser suite exercises this workflow with a synthetic fixture. Any real campaign must follow the [acquisition protocol](protocol/PHASE6_ACQUISITION_PROTOCOL.md). Execution evidence requires validated measurement records.
