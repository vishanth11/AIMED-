#!/usr/bin/env python3
"""Figures for the IEEE Access manuscript, generated only from results/ and results/paper/."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ap = argparse.ArgumentParser(); ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
root = ap.parse_args().root
R1, R2, FIG = root / 'results' / 'base', root / 'results' / 'paper', root / 'figures'
FIG.mkdir(exist_ok=True)

C = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4']
MK = ['o', 's', '^', 'D', 'v']
INK, MUTED, GRID = '#1b1b1b', '#5f5f5f', '#e4e4e4'
MFR = ['Infineon', 'ROHM', 'STMicroelectronics', 'Wolfspeed', 'onsemi']
MFR_LBL = ['Infineon', 'ROHM', 'ST', 'Wolfspeed', 'onsemi']
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8.5,
                     'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5, 'legend.fontsize': 7, 'axes.edgecolor': '#8a8a8a',
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
                     'grid.linewidth': .6, 'axes.axisbelow': True, 'legend.frameon': False, 'savefig.dpi': 600,
                     'xtick.color': MUTED, 'ytick.color': MUTED, 'axes.labelcolor': INK, 'lines.linewidth': 1.4})
W1, W2 = 3.5, 7.16


def save(fig, name):
    fig.savefig(FIG / f'{name}.png', bbox_inches='tight', pad_inches=0.03, facecolor='white')
    plt.close(fig)


# Fig. 1 framework --------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(W2, 2.7)); ax.axis('off'); ax.grid(False); ax.set_xlim(0, 100); ax.set_ylim(0, 42)
def box(x, y, w, h, t, fc, ec, fs=6.4):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.25,rounding_size=0.9', fc=fc, ec=ec, lw=.8))
    ax.text(x + w / 2, y + h / 2, t, ha='center', va='center', fontsize=fs, color=INK, linespacing=1.25)
def arr(x0, y0, x1, y1):
    ax.annotate('', xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle='-|>', color='#555', lw=.8, shrinkA=0, shrinkB=0))
B, O, G = ('#e3edf8', '#2a78d6'), ('#fbe6dc', '#c95a2b'), ('#e0f3ea', '#178c62')
box(0.5, 14, 13, 14, 'Official\ndatasheets\n6 manufacturers\n45 devices\n281 points', *B, fs=5.9)
box(16.5, 14, 13, 14, '1200 V cohort\n5 manufacturers\n15 devices\n240 points\n62 curves', *B, fs=5.9)
arr(13.8, 21, 16.2, 21)
box(33, 28, 28, 12.5, 'Zero-shot prediction\n(no switching data of target device)\nRidge · RF · ET · XGBoost · MLP\nraw vs physics-aware features', *B)
box(33, 1.5, 28, 12.5, 'One-shot prediction\n(one datasheet table point E_ref)\nV·I scaling rule\nfitted power-law scaling law', *G)
arr(29.8, 23, 32.7, 33); arr(29.8, 19, 32.7, 8)
box(64.5, 28, 18, 12.5, 'Evaluation ladder\nrow-random\ncurve-group\ndevice / manufacturer\nheld-out', *O)
box(64.5, 1.5, 18, 12.5, 'Split conformal\nabs / rel / log / CQR\npoint- vs curve-level\ncalibration', *O)
arr(61.3, 34, 64.2, 34); arr(61.3, 8, 64.2, 8)
box(86, 14, 13.5, 14, 'Outputs\nMAE, R²\nSHAP stability\ncoverage\ninterval width', '#f2f2f2', '#777')
arr(82.8, 32, 85.8, 25); arr(82.8, 10, 85.8, 17)
save(fig, 'Fig1_framework')

# Fig. 2 protocol ladder ---------------------------------------------------------------------
s = pd.read_csv(R2 / 'A_protocol_ladder_summary.csv')
protos = ['row_random', 'curve_group', 'device_ood', 'manufacturer_ood']
plbl = ['Row-\nrandom', 'Curve-\ngroup', 'Device-\nheld-out', 'Manufacturer-\nheld-out']
learn = [('XGBoost', 'XGBoost (physics)', C[0], 'o', '-'), ('XGBoost_raw', 'XGBoost (raw)', C[0], 'o', '--'),
         ('ExtraTrees', 'Extra Trees', C[2], '^', '-'), ('RandomForest', 'Random Forest', C[3], 'D', '-'),
         ('MLP', 'MLP', C[1], 's', '-'), ('Ridge', 'Ridge', C[4], 'v', '-')]
fig, ax = plt.subplots(figsize=(W1, 2.6))
x = np.arange(4)
for j, (l, lab, col, mk, ls) in enumerate(learn):
    d = s[s.learner == l].set_index('protocol').reindex(protos)
    off = (j - 2.5) * 0.045
    ax.errorbar(x + off, d.MAE_mean, yerr=d.MAE_sd.fillna(0), color=col, marker=mk, ls=ls, ms=4,
                mfc='white' if ls == '--' else col, capsize=1.5, lw=1, label=lab)
ax.set_xticks(x); ax.set_xticklabels(plbl); ax.set_ylabel('MAE of $E_{sw}$ (µJ)'); ax.set_ylim(0, 360)
ax.legend(ncol=2, loc='upper left', handlelength=2.2)
save(fig, 'Fig2_protocol_ladder')

# Fig. 3 per-manufacturer one-shot comparison ------------------------------------------------
a = pd.read_csv(R2 / 'C_anchored_summary.csv')
meths = [('zero_shot_XGB', 'Zero-shot XGBoost', C[0], None), ('scaling_rule_VI', 'V·I scaling rule (one-shot)', C[1], '////'),
         ('scaling_law_fitted', 'Fitted scaling law (one-shot)', C[2], None)]
fig, ax = plt.subplots(figsize=(W1, 2.5))
w = .26
for j, (m, lab, col, hatch) in enumerate(meths):
    d = a[a.method == m].set_index('scope').reindex(MFR + ['pooled'])
    bars = ax.bar(np.arange(6) + (j - 1) * w, d.MAE_mean, w, color=col, hatch=hatch, edgecolor='white', lw=0, label=lab)
ax.set_xticks(np.arange(6)); ax.set_xticklabels(['Infineon', 'ROHM', 'ST', 'Wolf-\nspeed', 'onsemi', 'Pooled']); ax.set_ylabel('MAE (µJ), non-anchor points')
ax.legend(loc='upper left'); ax.set_ylim(0, 420)
for xi, v in enumerate(a[(a.method == 'scaling_law_fitted')].set_index('scope').reindex(MFR + ['pooled']).MAE_mean):
    ax.text(xi + w, v + 6, f'{v:.0f}', ha='center', fontsize=6.5, color=INK)
save(fig, 'Fig3_oneshot_by_manufacturer')

# Fig. 4 parity plots -------------------------------------------------------------------------
p = pd.read_csv(R2 / 'C_anchored_predictions_per_seed.csv')
p = p[(p.seed == p.seed.min()) & (~p.is_anchor)]
fig, axs = plt.subplots(2, 1, figsize=(W1, 5.6), sharex=True, sharey=True)
for ax, (m, title) in zip(axs, [('zero_shot_XGB', '(a) Zero-shot XGBoost (manufacturer held out)'),
                                ('scaling_law_fitted', '(b) One-shot fitted scaling law')]):
    for k, mf in enumerate(MFR):
        d = p[p.manufacturer == mf]
        ax.scatter(d.y_uJ, np.maximum(d[m], 5), s=12, marker=MK[k], color=C[k], edgecolor='white', lw=.3, label=MFR_LBL[k])
    ax.plot([5, 6000], [5, 6000], color=MUTED, lw=.8, ls='--')
    for f in (0.5, 2):
        ax.plot([5, 6000], [5 * f, 6000 * f], color=GRID, lw=.8, ls=':')
    ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlim(5, 6000); ax.set_ylim(5, 6000)
    ax.set_title(title, loc='left'); ax.set_xlabel('Datasheet $E_{sw}$ (µJ)')
    mae = np.mean(np.abs(p.y_uJ - p[m])); ax.text(7, 3000, f'MAE {mae:.1f} µJ', fontsize=7.5, color=INK)
[a_.set_ylabel('Predicted $E_{sw}$ (µJ)') for a_ in axs]; axs[0].set_xlabel(''); axs[1].legend(loc='lower right', ncol=1)
save(fig, 'Fig4_parity')

# Fig. 5 conformal coverage vs width --------------------------------------------------------
cp = pd.read_csv(R2 / 'D_cp_variants_summary.csv')
sel = cp[cp.calibration.isin(['source_point', 'source_curve'])].copy()
bases = [('zero_shot', 'Zero-shot XGBoost', C[0]), ('scaling_law', 'Fitted scaling law', C[2]), ('anchored', 'Anchored XGBoost ratio', C[3])]
smk = {'abs': 'o', 'rel': 's', 'log': '^', 'cqr': 'D'}
fig, ax = plt.subplots(figsize=(W1, 3.2))
for b, lab, col in bases:
    for _, r in sel[sel.base == b].iterrows():
        filled = r.calibration == 'source_curve'
        ax.scatter(r.median_rel_width, 100 * r.macro_coverage, marker=smk[r.score], s=28,
                   facecolor=col if filled else 'white', edgecolor=col, lw=1.1)
ax.axhline(90, color=MUTED, ls='--', lw=.8); ax.text(0.45, 90.6, 'nominal 90%', fontsize=6.5, color=MUTED, ha='left')
from matplotlib.lines import Line2D
h = [Line2D([], [], marker='o', ls='', color=col, label=lab, ms=5) for _, lab, col in bases]
h += [Line2D([], [], marker=smk[k], ls='', mfc='#888', mec='#888', ms=5, label=k.upper() if k == 'cqr' else f'{k} score') for k in smk]
h += [Line2D([], [], marker='o', ls='', mfc='white', mec='#555', ms=5, label='point-level calib.'),
      Line2D([], [], marker='o', ls='', mfc='#555', mec='#555', ms=5, label='curve-level calib.')]
ax.legend(handles=h, loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=6.3, columnspacing=.8, handletextpad=.2)
ax.set_xlabel('Median interval width / $E_{sw}$'); ax.set_ylabel('Manufacturer-macro coverage (%)')
ax.set_ylim(55, 100); ax.set_xlim(0.4, 3.45)
save(fig, 'Fig7_cp_coverage_width')

# Fig. 6 SHAP ------------------------------------------------------------------------------
sh = pd.read_csv(R1 / 'shap_global_macro.csv', index_col=0).iloc[:10, 0]
lbl = {'VxI_kW': 'V$_{DD}$·I$_D$', 'Rg_ext_ohm': 'R$_{g,ext}$', 'ID_A': 'I$_D$', 'ECoss_linear_uJ': '½C$_{oss}$V$_{DD}^2$',
       'Rg_total_ohm': 'R$_{g,tot}$', 'temperature_C': 'T', 'QgV_uJ': 'Q$_g$V$_{DD}$', 'Rds_I2_W': 'R$_{DS(on)}$I$_D^2$',
       'ciss_pF': 'C$_{iss}$', 'crss_pF': 'C$_{rss}$'}
phys = {'VxI_kW', 'ECoss_linear_uJ', 'Rg_total_ohm', 'QgV_uJ', 'Rds_I2_W'}
fig, ax = plt.subplots(figsize=(W1, 2.4))
yy = np.arange(len(sh))[::-1]
ax.barh(yy, sh.values, color=[C[0] if k in phys else '#9fbfe6' for k in sh.index], height=.62)
ax.set_yticks(yy); ax.set_yticklabels([lbl.get(k, k) for k in sh.index]); ax.grid(axis='y', visible=False)
for y_, v in zip(yy, sh.values):
    ax.text(v + 2, y_, f'{v:.0f}', va='center', fontsize=6.5)
ax.set_xlabel('Mean |SHAP| over held-out manufacturers (µJ)'); ax.set_xlim(0, 185)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=C[0], label='physics-aware feature'), Patch(color='#9fbfe6', label='raw feature')], loc='lower right')
save(fig, 'Fig6_shap')
print('figures written to', FIG.relative_to(root).as_posix())

# Fig. 7 device-level paired comparison ----------------------------------------------------
dv = pd.read_csv(R2 / 'E_device_effects_oneshot.csv')
dv['mi'] = dv.manufacturer.map({m: i for i, m in enumerate(MFR)})
dv = dv.sort_values(['mi', 'MAE_zero_shot'])
fig, ax = plt.subplots(figsize=(W1, 2.6))
xs = np.arange(len(dv))
for x_, (_, r) in zip(xs, dv.iterrows()):
    col = C[int(r.mi)]
    ax.plot([x_, x_], [r.MAE_zero_shot, r.MAE_scaling_law], color=col, lw=1, alpha=.7)
    ax.scatter(x_, r.MAE_zero_shot, marker='o', s=22, facecolor='white', edgecolor=col, lw=1.1, zorder=3)
    ax.scatter(x_, r.MAE_scaling_law, marker=MK[int(r.mi)], s=22, color=col, zorder=3)
ax.set_yscale('log'); ax.set_ylabel('Device MAE (µJ)')
ax.set_xticks(xs); ax.set_xticklabels([k.split('_', 1)[1] for k in dv.device_key], rotation=70, fontsize=5.4, ha='right')
from matplotlib.lines import Line2D
h = [Line2D([], [], marker='o', ls='', mfc='white', mec='#555', ms=5, label='zero-shot XGBoost'),
     Line2D([], [], marker='o', ls='', color='#555', ms=5, label='fitted scaling law')]
h += [Line2D([], [], marker=MK[i], ls='', color=C[i], ms=4.5, label=MFR_LBL[i]) for i in range(5)]
ax.legend(handles=h, ncol=4, loc='upper center', bbox_to_anchor=(0.5, 1.22), fontsize=6.2, columnspacing=.6, handletextpad=.2)
ax.grid(axis='x', visible=False)
save(fig, 'Fig5_device_paired')
print('Fig5_device_paired written')

# Fig. 8 external check on published DPT energies (3.3 kV JBSFET) ---------------------------
xp = R2 / 'F_external_points_primary_anchor.csv'
if xp.exists():
    pp = pd.read_csv(xp); pp = pp[pp.component == 'Esw']
    sens = pd.read_csv(R2 / 'F_external_all_anchor_sensitivity.csv'); sens = sens[sens.component == 'Esw'].copy()
    sens['V'] = sens.anchor.str.extract(r'_(\d+)V_')[0].astype(int)
    meas = pd.read_csv(root / 'data/external_3.3kV_DPT/PUBLIC_DPT_36_SOURCE_LABELED.csv')
    anc = meas[meas.record_id == 'NC2021_25C_1000V_20A'].iloc[0]
    fig, axs = plt.subplots(2, 1, figsize=(W1, 5.0), gridspec_kw={'height_ratios': [1.15, 1]})
    ax = axs[0]
    mm = [('anchor value unchanged', 'anchor value unchanged', '#9a9a9a', 'o', 'none'),
          ('V-I proportional rule', 'V·I rule', C[1], 's', None),
          ('scaling law fitted on 1200 V cohort', 'scaling law (1200 V fit)', C[2], '^', None)]
    for m, lab, col, mk, fc in mm:
        g = pp[pp.method == m]
        ax.scatter(g.y_uJ / 1000, g.pred_uJ / 1000, marker=mk, s=18, facecolor=(col if fc is None else 'none'), edgecolor=col, lw=.9, label=lab, zorder=3)
    ax.scatter([anc.Esw_uJ / 1000], [anc.Esw_uJ / 1000], marker='*', s=90, color=INK, zorder=4, label='anchor (1000 V, 20 A, 25 °C)')
    lim = [0.25, 12]
    ax.plot(lim, lim, ls='--', color=MUTED, lw=.9); ax.plot(lim, [l * 2 for l in lim], ls=':', color=MUTED, lw=.8); ax.plot(lim, [l / 2 for l in lim], ls=':', color=MUTED, lw=.8)
    ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel('Published DPT $E_{sw}$ (mJ)')
    for f_ in (ax.set_xticks, ax.set_yticks): f_([0.3, 1, 3, 10])
    ax.set_xticklabels(['0.3', '1', '3', '10']); ax.set_yticklabels(['0.3', '1', '3', '10']); ax.minorticks_off()
    ax.set_title('(a) One anchor, 26 evaluation points', loc='left'); ax.legend(loc='upper left', fontsize=6.3)
    ax = axs[1]
    for j, (m, lab, col, mk) in enumerate([('V-I proportional rule', 'V·I rule', C[1], 's'), ('scaling law fitted on 1200 V cohort', 'scaling law (1200 V fit)', C[2], '^')]):
        for i, v in enumerate([500, 1000, 1500]):
            g = sens[(sens.method == m) & (sens.V == v)].MAPE_pct.to_numpy()
            xj = i + (j - .5) * .32 + np.linspace(-.07, .07, len(g))
            ax.scatter(xj, g, marker=mk, s=14, color=col, alpha=.85, label=lab if i == 0 else None, zorder=3)
            ax.plot([i + (j - .5) * .32 - .12, i + (j - .5) * .32 + .12], [np.median(g)] * 2, color=INK, lw=1.3, zorder=4)
    ax.set_xticks([0, 1, 2]); ax.set_xticklabels(['500 V\n(15% of rating)', '1000 V\n(30%)', '1500 V\n(45%)'])
    ax.set_xlabel('Bus voltage of the anchor point'); ax.set_ylabel('MAPE of $E_{sw}$ (%)'); ax.set_yscale('log')
    ax.set_title('(b) Each point used as anchor; bars: median', loc='left')
    ax.set_yticks([10, 20, 50, 100, 200]); ax.set_yticklabels(['10', '20', '50', '100', '200']); ax.minorticks_off(); ax.legend(loc='upper right', fontsize=6.3)
    ax.grid(axis='x', visible=False)
    fig.tight_layout(h_pad=1.2)
    save(fig, 'Fig8_external_dpt')
    print('Fig8_external_dpt written')
