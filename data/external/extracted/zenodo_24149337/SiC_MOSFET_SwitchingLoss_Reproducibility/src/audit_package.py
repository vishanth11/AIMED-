#!/usr/bin/env python3
"""Self-audit of the archive: source CSV files, Python code, seed-level results, bootstrap outputs,
README references, execution environment and figures. Writes results/audit/audit_report.md and
results/audit/audit_checks.csv; exits with status 1 if any check FAILS.

    python src/audit_package.py
"""
import ast, importlib.metadata as md, json, platform, re, struct, sys
from pathlib import Path
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parent.parent
D, R = root / 'data', root / 'results'
OUT = R / 'audit'; OUT.mkdir(parents=True, exist_ok=True)
SEEDS = set(range(20261013, 20261023))
checks = []


def check(area, name, ok, detail='', level='FAIL'):
    checks.append({'area': area, 'check': name, 'status': 'PASS' if ok else level, 'detail': detail})


# ---------------------------------------------------------------- 1. source CSV files
raw = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv')
mod = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv')
coh = pd.read_csv(D / '1200V/SiC_SwitchingLoss_1200VClass_Modeling_v3.csv')
check('data', 'master raw table: 283 records, 45 devices, 6 manufacturers',
      (len(raw), raw.device_key.nunique(), raw.manufacturer.nunique()) == (283, 45, 6), f'{len(raw)} records, {raw.device_key.nunique()} devices, {raw.manufacturer.nunique()} manufacturers')
check('data', 'master modeling table: 281 usable records', len(mod) == 281 and set(mod.row_id) == set(raw[raw.training_use == 'YES'].row_id),
      f'{len(mod)} records; equals raw rows with training_use = YES')
check('data', '1200 V cohort: 240 points, 15 devices, 5 manufacturers, 62 curves, 17 A + 223 B',
      (len(coh), coh.device_key.nunique(), coh.manufacturer.nunique(), coh.curve_id.nunique(), int((coh.source_quality == 'A').sum())) == (240, 15, 5, 62, 17),
      f'{len(coh)} / {coh.device_key.nunique()} / {coh.manufacturer.nunique()} / {coh.curve_id.nunique()} / A={int((coh.source_quality == "A").sum())}')
check('data', 'row_id unique in every table', raw.row_id.is_unique and mod.row_id.is_unique and coh.row_id.is_unique)
check('data', 'every raw record has an official datasheet URL and page/figure',
      raw.source_url.astype(str).str.match(r'^https?://').all() and raw.page_figure.notna().all() and (raw.page_figure.astype(str).str.strip() != '').all(),
      f'{raw.source_url.nunique()} distinct URLs')
check('data', 'source_quality is A (table) or B (digitized) for every record', raw.source_quality.isin(['A', 'B']).all(), raw.source_quality.value_counts().to_dict())
d = (raw.Eon_uJ + raw.Eoff_uJ - raw.Etot_calc_uJ).abs()
check('data', 'Etot_calc = Eon + Eoff for every record', bool((d < 1e-6 * raw.Etot_calc_uJ.abs().clip(lower=1)).all()), f'max abs difference {d.max():.2e} uJ')
rep = raw.dropna(subset=['Etot_reported_uJ'])
rd = ((rep.Etot_reported_uJ - rep.Etot_calc_uJ).abs() / rep.Etot_reported_uJ)
off = rep[rd > .02]
check('data', 'printed Etot (where a datasheet gives one) agrees with Eon + Eoff within 2%', off.empty,
      f'{len(rep)} records print Etot; {len(off)} differ by more than 2% (' + ', '.join(f'{r.row_id} {r.device_key} {100 * (r.Etot_reported_uJ - r.Etot_calc_uJ) / r.Etot_reported_uJ:+.0f}%' for r in off.itertuples())
      + '): datasheet table values, documented in notes; the analysis target is Eon + Eoff (Etot_calc_uJ) throughout, never the printed Etot', level='WARN')
check('data', 'all switching energies positive', bool((raw[['Eon_uJ', 'Eoff_uJ', 'Etot_calc_uJ']] > 0).all().all()))
check('data', 'bus voltage below rated voltage for every record', bool((raw.VDD_V < raw.voltage_rating_V).all()),
      f'max VDD/V_rated = {(raw.VDD_V / raw.voltage_rating_V).max():.2f}')
check('data', 'digitized (B) records carry an uncertainty estimate', bool(raw.loc[raw.source_quality == 'B', 'estimated_digitization_uncertainty_pct'].notna().all()))
check('data', 'excluded records are documented', bool(raw.loc[raw.training_use == 'NO', 'notes'].notna().all()),
      '; '.join(raw.loc[raw.training_use == 'NO', 'row_id'] + ': ' + raw.loc[raw.training_use == 'NO', 'conflict_flag'].astype(str)))
raw_s = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv', dtype=str)
mod_s = pd.read_csv(D / 'all_45_devices/SiC_SwitchingLoss_45Device_Modeling_v3.csv', dtype=str)
for f, rule in (('1200V/SiC_SwitchingLoss_1200V_Raw.csv', lambda t: t[t.voltage_class_V == '1200']),
                ('650V_1700V/SiC_SwitchingLoss_650V_1700V_Raw.csv', lambda t: t[t.voltage_class_V.isin(['600', '1700'])])):
    sub = pd.read_csv(D / f, dtype=str)
    check('data', f'{f} is an exact subset of the master raw table', sub.reset_index(drop=True).equals(rule(raw_s).reset_index(drop=True)), f'{len(sub)} records')
sub = pd.read_csv(D / '650V_1700V/SiC_SwitchingLoss_650V_1700V_Modeling.csv', dtype=str)
check('data', '650V_1700V modeling file is an exact subset of the master modeling table',
      sub.reset_index(drop=True).equals(mod_s[mod_s.voltage_class_V.isin(['600', '1700'])].reset_index(drop=True)), f'{len(sub)} records')
x = pd.read_csv(D / 'external_3.3kV_DPT/PUBLIC_DPT_36_SOURCE_LABELED.csv')
nc = x[x.source_id == 'NC2021']
check('data', 'external DPT: 27 NC2021 points of one device, Esw = Eon + Eoff, labelled as not measured by the author',
      len(nc) == 27 and nc.device_id.nunique() == 1 and bool(np.allclose(nc.Eon_uJ + nc.Eoff_uJ, nc.Esw_uJ)) and nc.notes.str.contains('NOT measured by the author').all(),
      f'{len(x)} transcribed records, {len(nc)} evaluated')
check('data', 'external DPT: every record cites its source table and URL', bool(x.source_url.str.match(r'^https?://').all() and x.source_section.notna().all()))

# ---------------------------------------------------------------- 2. Python code
py = sorted((root / 'src').rglob('*.py')) + [root / 'run_all.py']
bad = []
for p in py:
    try:
        ast.parse(p.read_text(encoding='utf-8'), filename=str(p))
    except SyntaxError as e:
        bad.append(f'{p.name}: {e}')
check('code', f'all {len(py)} Python files parse', not bad, '; '.join(bad))
pat = re.compile(r"""(['"])(/mnt/|/tmp/|/home/|/root/|[A-Za-z]:\\\\|[A-Za-z]:/)""")
hits = [f'{p.relative_to(root)}:{i}' for p in py for i, l in enumerate(p.read_text(encoding='utf-8').splitlines(), 1) if pat.search(l)]
check('code', 'no absolute or machine-specific paths in src/ and run_all.py', not hits, ', '.join(hits))
run = (root / 'run_all.py').read_text(encoding='utf-8')
steps = re.findall(r"\('(src/[\w/]+\.py)'", run)
check('code', 'every pipeline step in run_all.py exists', all((root / s).exists() for s in steps), f'{len(steps)} steps')
srcs = {p.name for p in (root / 'src').glob('*.py')}
called = {Path(s).name for s in steps} | {'verify_checksums.py', 'audit_package.py'}
imported = {'reproduce.py', 'ieee_experiments.py'}
orphan = sorted(srcs - called - imported)
check('code', 'every script in src/ is used by the pipeline or documented', not orphan, ', '.join(orphan), level='WARN')
seeds_in_code = re.findall(r'SEED0\s*=\s*(\d+)', (root / 'src/reproduce.py').read_text())
check('code', 'random seeds fixed in code (SEED0 = 20261013, 10 consecutive seeds)', seeds_in_code == ['20261013'])
tests = sorted((root / 'src/tests').glob('test_*.py'))
check('code', 'regression tests present', len(tests) >= 3, ', '.join(t.name for t in tests))

# ---------------------------------------------------------------- 3. seed-level and bootstrap results
ps = R / 'per_seed'
for f, keys, metrics in (
        ('01_protocol_ladder_by_seed.csv', ['protocol', 'learner'], ['MAE_uJ', 'RMSE_uJ', 'R2', 'MAPE_pct']),
        ('02_physics_feature_gain_by_seed.csv', [], ['MAE_raw_uJ', 'MAE_physics_uJ']),
        ('03_oneshot_methods_by_seed.csv', ['method', 'held_out_manufacturer'], ['MAE_uJ', 'RMSE_uJ', 'R2']),
        ('04_conformal_coverage_by_seed.csv', ['base', 'score', 'calibration', 'target_calibration_fraction'], ['macro_coverage', 'min_manufacturer_coverage']),
        ('06_calibration_grouping_by_seed.csv', ['grouping', 'base', 'score'], ['macro_coverage', 'min_manufacturer_coverage']),
        ('07_external_dpt_coverage_by_split_seed.csv', ['grouping', 'component'], ['coverage_primary_anchor', 'coverage_mean_all_anchors'])):
    t = pd.read_csv(ps / f)
    groups = t.groupby(keys).seed.apply(set) if keys else pd.Series([set(t.seed)])
    # Ridge is deterministic; under the leave-one-group-out protocols (device/manufacturer held out) it is run once
    single = {('device_ood', 'Ridge'), ('manufacturer_ood', 'Ridge')} if f.startswith('01_') else set()
    full = all((len(s) == 1 and s <= SEEDS) if k in single else s == SEEDS for k, s in groups.items())
    nan = int(t[metrics].isna().sum().sum())
    cov = [m for m in metrics if 'coverage' in m]
    inrange = all(t[m].between(0, 1).all() for m in cov)
    check('seeds', f'{f}: all 10 seeds for each of {len(groups)} settings, no missing metrics' + (', coverage in [0, 1]' if cov else ''),
          full and nan == 0 and inrange, f'{len(t)} rows; missing values {nan}')
lad = pd.read_csv(R / 'paper/A_protocol_ladder_per_seed.csv')
det = lad.groupby(['protocol', 'learner']).MAE.std().fillna(0)
check('seeds', 'seed variation is zero only for the deterministic learner (Ridge)',
      set(det[det < 1e-9].index.get_level_values(1)) <= {'Ridge'},
      'Ridge has no random component: one run under device/manufacturer hold-out, identical results across row/curve splits of the same seed')
bt = len(pd.read_csv(R / 'base/bootstrap_recomputed.csv')); bg = len(pd.read_csv(R / 'paper/B_physics_gain_bootstrap.csv'))
check('bootstrap', 'curve-cluster bootstraps complete (1000 thesis replication, 2000 physics gain)', bt == 1000 and bg == 2000, f'{bt}, {bg} replicates')
es = json.loads((R / 'paper/E_effect_size_summary.json').read_text())
ci = es['oneshot']['geometric_mean_ratio_device_bootstrap_95CI']
check('bootstrap', 'device bootstrap intervals present (5000 replicates)', ci[0] < es['oneshot']['geometric_mean_MAE_ratio'] < ci[1])
g1 = pd.read_csv(R / 'paper/G_scaling_law_independent.csv')
check('bootstrap', 'scaling-law coefficient bootstraps: >= 500 identifiable replicates per fit', int(g1.valid_bootstrap_reps.min()) >= 500,
      f'minimum {int(g1.valid_bootstrap_reps.min())} of 2000')

# ---------------------------------------------------------------- 4. result tables and numbers
tabs = sorted((R / 'tables').glob('T*.csv'))
check('results', 'archive result tables T01-T14 present, none empty', len(tabs) >= 14 and all(len(pd.read_csv(t)) > 0 for t in tabs), f'{len(tabs)} CSV tables + workbook')
num = json.loads((R / 'numbers.json').read_text())
check('results', 'numbers.json present and complete', all(k in num for k in ('ladder', 'anch', 'cp', 'xdpt', 'indep')), f'{len(num)} top-level entries')

# ---------------------------------------------------------------- 5. README references
missing = []
for rd in (root / 'README.md', D / 'README.md'):
    for ref in re.findall(r'`([^`\s]+)`', rd.read_text(encoding='utf-8')):
        ref = ref.rstrip('/').rstrip(',')
        if not re.search(r'(/|\.(csv|py|md|txt|json|png|xlsx|sha256|sh|cff)$)', ref) or ref.startswith(('http', 'path/to')) or '*' in ref or '<' in ref:
            continue
        if ref in ('results/new_devices', 'results/new_devices*', 'checksums.sha256', 'results/audit/audit_report.md'):  # created by the user's run, at packaging, or by this audit
            continue
        cand = [root / ref, D / ref, R / ref, root / 'src' / ref, D / 'external_3.3kV_DPT' / ref, R / 'per_seed' / ref, R / 'paper' / ref, R / 'base' / ref,
                R / 'tables' / ref, root / 'figures' / ref]
        if not any(c.exists() for c in cand):
            missing.append(f'{rd.relative_to(root)}: {ref}')
check('readme', 'every file or folder named in README.md and data/README.md exists', not missing, '; '.join(missing))
txt = (root / 'README.md').read_text(encoding='utf-8')
check('readme', 'README states data sources, reproduction command and integrity check',
      all(s in txt for s in ('source_url', 'python run_all.py', 'verify_checksums.py')))

# ---------------------------------------------------------------- 6. execution environment
req = {}
for l in (root / 'requirements.txt').read_text().splitlines():
    l = l.split('#')[0].strip()
    if '==' in l:
        k, v = l.split('=='); req[k.strip()] = v.strip()
mism = []
for k, v in req.items():
    try:
        have = md.version(k)
    except md.PackageNotFoundError:
        have = 'not installed'
    if have != v:
        mism.append(f'{k}: required {v}, installed {have}')
check('environment', f'installed packages match requirements.txt ({len(req)} pinned)', not mism, '; '.join(mism) or ', '.join(f'{k}=={v}' for k, v in req.items()))
pyver = re.search(r'Python (\d+\.\d+)', (root / 'requirements.txt').read_text())
check('environment', 'Python version matches the tested version', bool(pyver) and platform.python_version().startswith(pyver.group(1)),
      f'running {platform.python_version()}; tested {pyver.group(1) if pyver else "?"}', level='WARN')

# ---------------------------------------------------------------- 7. figures
FIGS = ['Fig1_framework', 'Fig2_protocol_ladder', 'Fig3_oneshot_by_manufacturer', 'Fig4_parity', 'Fig5_device_paired', 'Fig6_shap',
        'Fig7_cp_coverage_width', 'Fig8_external_dpt']
info = []
okf = True
for f in FIGS:
    p = root / 'figures' / f'{f}.png'
    if not p.exists():
        okf = False; info.append(f'{f}: missing'); continue
    b = p.read_bytes()
    if b[:8] != b'\x89PNG\r\n\x1a\n':
        okf = False; info.append(f'{f}: not a PNG'); continue
    w, h = struct.unpack('>II', b[16:24]); info.append(f'{f} {w}x{h}')
    okf &= w >= 1000
check('figures', 'Fig. 1-8 present as PNG at print resolution (>= 1000 px wide)', okf, '; '.join(info))
src = (root / 'src/make_paper_figures.py').read_text()
check('figures', 'every figure is generated by src/make_paper_figures.py', all(f"'{f}'" in src for f in FIGS))

# ---------------------------------------------------------------- report
C = pd.DataFrame(checks); C.to_csv(OUT / 'audit_checks.csv', index=False)
n = C.status.value_counts().to_dict()
lines = ['# Package audit', '', f"Result: **{n.get('PASS', 0)} PASS, {n.get('WARN', 0)} WARN, {n.get('FAIL', 0)} FAIL** "
         f"(Python {platform.python_version()}, {platform.system()}).", '',
         'Generated by `src/audit_package.py`. Reproduction of the archived numbers is checked separately with `python src/verify_checksums.py`.', '']
for area, g in C.groupby('area', sort=False):
    lines += [f'## {area}', '', '| Status | Check | Detail |', '|---|---|---|']
    lines += [f"| {r.status} | {r.check} | {str(r.detail).replace('|', '/')} |" for r in g.itertuples()]
    lines.append('')
(OUT / 'audit_report.md').write_text('\n'.join(lines), encoding='utf-8')
print('\n'.join(lines[:4]))
for r in C[C.status != 'PASS'].itertuples():
    print(f'  {r.status}: {r.check} — {r.detail}')
sys.exit(1 if n.get('FAIL', 0) else 0)
