#!/usr/bin/env python3
"""Reproduce every number, table and figure of the manuscript (Windows, macOS, Linux).

    python -m pip install -r requirements.txt
    python run_all.py            # about 5-6 min on one CPU core

Steps run in order with the current Python interpreter; console output of each step is written
to the log file shown. The run ends with the regression tests in src/tests.
"""
import subprocess, sys, time
from pathlib import Path

root = Path(__file__).resolve().parent
(root / 'results' / 'base').mkdir(parents=True, exist_ok=True)
(root / 'results' / 'paper').mkdir(parents=True, exist_ok=True)
(root / 'results' / 'audit').mkdir(parents=True, exist_ok=True)
STEPS = [
    ('src/reproduce.py', [], 'results/base/run_log.txt', 'thesis replication: XGBoost manufacturer hold-out, split CP, bootstrap'),
    ('src/extended_validation.py', [], 'results/base/extended_run_log.txt', 'E_on/E_off, 650/1700 V stress test, SHAP, digitization Monte Carlo'),
    ('src/ieee_experiments.py', [], 'results/paper/run_log.txt', 'protocol ladder, physics features, one-shot scaling law, CP variants'),
    ('src/robustness_ieee.py', [], 'results/paper/robustness_log.txt', 'one-shot robustness subsets, device-level effect sizes'),
    ('src/reviewer_checks.py', [], 'results/paper/reviewer_checks_log.txt', 'independent per-manufacturer fits, CP calibration grouping'),
    ('src/validate_new_devices.py', ['--selfcheck'], 'results/paper/new_device_selfcheck_log.txt', 'new-device validator, self-check'),
    ('src/external_dpt_benchmark.py', [], 'results/paper/external_dpt_log.txt', 'external check on published 3.3 kV DPT data'),
    ('src/make_paper_figures.py', [], 'results/paper/figures_log.txt', 'Fig. 1-8'),
    ('src/collect_numbers.py', [], 'results/paper/collect_numbers_log.txt', 'results/numbers.json'),
    ('src/summarize_per_seed.py', [], 'results/paper/per_seed_log.txt', 'results/per_seed/ tables'),
    ('src/make_results_tables.py', [], 'results/paper/tables_log.txt', 'results/tables/ T01-T14 + workbook'),
    ('src/audit_package.py', [], 'results/audit/audit_log.txt', 'self-audit: data, code, seeds, README, environment, figures'),
]
t0 = time.time()
for script, args, log, what in STEPS:
    print(f'[{time.time() - t0:6.0f} s] {script:32s} {what}', flush=True)
    with open(root / log, 'w', encoding='utf-8') as fh:
        r = subprocess.run([sys.executable, script, *args], cwd=root, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit(f'FAILED: {script} (see {log})')
print(f'[{time.time() - t0:6.0f} s] regression tests')
r = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'src/tests', '-t', 'src/tests', '-v'], cwd=root)
if r.returncode:
    sys.exit('TESTS FAILED')
print('All results reproduced: see results/, figures/ and results/numbers.json.')
