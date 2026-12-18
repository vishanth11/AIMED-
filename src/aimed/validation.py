"""Module 3.3 / Phase 9: Three-level validation (Model A/B Twin, Independent 3-Physics FVM/Elasticity Solver, Real CSV)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any
import numpy as np
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve
import torch

from .config import compute_scales
from .data import OperatingCondition, generate_dataset
from .discovery import discover_coupling
from .metrics import evaluate_regime_nrmse
from .models import compare_model_a_vs_b, get_model_spec


class IndependentSiCSolver:
    """Level-2 independent NumPy/SciPy sparse solver across electrical, thermal, and mechanical PDEs.

    Differs numerically from PyTorch SiCMOSFETSimulator by using:
    - Harmonic-mean face conductivities for variable-coefficient electrical & thermal FVM;
    - Steady-state / pseudo-transient thermal FVM solve via SciPy sparse LU;
    - Independent SciPy sparse 2D plane-strain Navier-Cauchy elasticity solve.
    """

    def __init__(self, cfg: dict[str, Any], nx: int = 11, ny: int = 11) -> None:
        self.cfg = cfg
        self.scales = compute_scales(cfg)
        self.nx = nx
        self.ny = ny
        dev = cfg["device"]
        self.lx = float(dev["lx_um"]) / float(dev["ly_um"])
        self.ly = 1.0
        self.hx = self.lx / (nx - 1)
        self.hy = self.ly / (ny - 1)
        xs = np.linspace(0.0, self.lx, nx)
        ys = np.linspace(0.0, self.ly, ny)
        self.yy, self.xx = np.meshgrid(ys, xs, indexing="ij")
        ch_w = float(dev["channel_width_frac"]) * self.lx
        ch_d = float(dev["channel_depth_frac"]) * self.ly
        self.source_top = self.xx[-1, :] <= ch_w + 1e-12
        self.channel_region = (self.xx <= ch_w + 1e-12) & (self.yy >= self.ly - ch_d - 1e-12)

    def _solve_harmonic_electrical(self, D: np.ndarray, vds_nd: float) -> np.ndarray:
        ny, nx = self.ny, self.nx
        A = lil_matrix((ny * nx, ny * nx), dtype=float)
        b = np.zeros(ny * nx, dtype=float)
        hx2, hy2 = self.hx ** 2, self.hy ** 2

        for j in range(ny):
            for i in range(nx):
                r = j * nx + i
                if j == 0:
                    A[r, r] = 1.0
                    b[r] = vds_nd
                    continue
                if j == ny - 1 and self.source_top[i]:
                    A[r, r] = 1.0
                    b[r] = 0.0
                    continue
                dc = D[j, i]
                il, ir = (i - 1 if i > 0 else i + 1), (i + 1 if i < nx - 1 else i - 1)
                jd, ju = (j - 1 if j > 0 else j + 1), (j + 1 if j < ny - 1 else j - 1)
                dl = 2.0 * dc * D[j, il] / (dc + D[j, il] + 1e-12)
                dr = 2.0 * dc * D[j, ir] / (dc + D[j, ir] + 1e-12)
                dd = 2.0 * dc * D[jd, i] / (dc + D[jd, i] + 1e-12)
                du = 2.0 * dc * D[ju, i] / (dc + D[ju, i] + 1e-12)
                A[r, r] = (dl + dr) / hx2 + (dd + du) / hy2
                A[r, j * nx + il] -= dl / hx2
                A[r, j * nx + ir] -= dr / hx2
                A[r, jd * nx + i] -= dd / hy2
                A[r, ju * nx + i] -= du / hy2
        return spsolve(A.tocsr(), b).reshape(ny, nx)

    def _step_harmonic_thermal(
        self, th_prev: np.ndarray, k: np.ndarray, q_j: np.ndarray, dt: float, th_amb: float, biot: float
    ) -> np.ndarray:
        ny, nx = self.ny, self.nx
        A = lil_matrix((ny * nx, ny * nx), dtype=float)
        b = (th_prev / dt + q_j).reshape(-1).copy()
        hx2, hy2 = self.hx ** 2, self.hy ** 2

        for j in range(ny):
            for i in range(nx):
                r = j * nx + i
                kc = k[j, i]
                il, ir = (i - 1 if i > 0 else i + 1), (i + 1 if i < nx - 1 else i - 1)
                ju = j + 1 if j < ny - 1 else j - 1
                kl = 2.0 * kc * k[j, il] / (kc + k[j, il] + 1e-12)
                kr = 2.0 * kc * k[j, ir] / (kc + k[j, ir] + 1e-12)
                ku = 2.0 * kc * k[ju, i] / (kc + k[ju, i] + 1e-12)
                diag = 1.0 / dt + (kl + kr) / hx2 + ku / hy2
                A[r, j * nx + il] -= kl / hx2
                A[r, j * nx + ir] -= kr / hx2
                A[r, ju * nx + i] -= ku / hy2
                if j == 0:
                    kd = kc
                    diag += kd / hy2 + 2.0 * biot / self.hy
                    A[r, 1 * nx + i] -= kd / hy2
                    b[r] += (2.0 * biot / self.hy) * th_amb
                else:
                    kd = 2.0 * kc * k[j - 1, i] / (kc + k[j - 1, i] + 1e-12)
                    diag += kd / hy2
                    A[r, (j - 1) * nx + i] -= kd / hy2
                A[r, r] = diag
        return spsolve(A.tocsr(), b).reshape(ny, nx)

    def _solve_independent_mechanical(self, theta: np.ndarray, side_mode: str, top_traction: float) -> np.ndarray:
        ny, nx = self.ny, self.nx
        n_tot = 2 * ny * nx
        lam, mu = self.scales.lambda_nd, self.scales.shear_nd
        c11 = lam + 2.0 * mu
        beta_th = (3.0 * lam + 2.0 * mu) * self.scales.alpha_th_nd
        dth_dy, dth_dx = np.gradient(theta, self.hy, self.hx)
        hx, hy = self.hx, self.hy
        hx2, hy2, hxy4 = hx ** 2, hy ** 2, 4.0 * hx * hy

        A = lil_matrix((n_tot, n_tot), dtype=float)
        b = np.zeros(n_tot, dtype=float)

        def uid(j: int, i: int, comp: int) -> int:
            return 2 * (j * nx + i) + comp

        for j in range(ny):
            for i in range(nx):
                rx, ry = uid(j, i, 0), uid(j, i, 1)
                if j == 0:
                    A[rx, rx] = 1.0
                    A[ry, ry] = 1.0
                    continue
                if j == ny - 1:
                    A[rx, uid(j, i, 0)] += 3.0 * mu / (2.0 * hy)
                    A[rx, uid(j - 1, i, 0)] += -4.0 * mu / (2.0 * hy)
                    A[rx, uid(j - 2, i, 0)] += 1.0 * mu / (2.0 * hy)
                    A[ry, uid(j, i, 1)] += 3.0 * c11 / (2.0 * hy)
                    A[ry, uid(j - 1, i, 1)] += -4.0 * c11 / (2.0 * hy)
                    A[ry, uid(j - 2, i, 1)] += 1.0 * c11 / (2.0 * hy)
                    if 0 < i < nx - 1:
                        A[rx, uid(j, i + 1, 1)] += mu / (2.0 * hx)
                        A[rx, uid(j, i - 1, 1)] += -mu / (2.0 * hx)
                        A[ry, uid(j, i + 1, 0)] += lam / (2.0 * hx)
                        A[ry, uid(j, i - 1, 0)] += -lam / (2.0 * hx)
                    b[ry] = top_traction + beta_th * theta[j, i]
                    continue
                if i == 0 or i == nx - 1:
                    if side_mode == "clamped":
                        A[rx, rx] = 1.0
                        A[ry, ry] = 1.0
                    else:
                        sgn = -1.0 if i == 0 else 1.0
                        i1, i2 = (1, 2) if i == 0 else (nx - 2, nx - 3)
                        A[rx, uid(j, i, 0)] += sgn * 3.0 * c11 / (2.0 * hx)
                        A[rx, uid(j, i1, 0)] += -sgn * 4.0 * c11 / (2.0 * hx)
                        A[rx, uid(j, i2, 0)] += sgn * 1.0 * c11 / (2.0 * hx)
                        A[rx, uid(j + 1, i, 1)] += lam / (2.0 * hy)
                        A[rx, uid(j - 1, i, 1)] += -lam / (2.0 * hy)
                        b[rx] = beta_th * theta[j, i]
                        A[ry, uid(j, i, 1)] += sgn * 3.0 * mu / (2.0 * hx)
                        A[ry, uid(j, i1, 1)] += -sgn * 4.0 * mu / (2.0 * hx)
                        A[ry, uid(j, i2, 1)] += sgn * 1.0 * mu / (2.0 * hx)
                        A[ry, uid(j + 1, i, 0)] += mu / (2.0 * hy)
                        A[ry, uid(j - 1, i, 0)] += -mu / (2.0 * hy)
                    continue

                A[rx, uid(j, i, 0)] = -2.0 * c11 / hx2 - 2.0 * mu / hy2
                A[rx, uid(j, i + 1, 0)] = c11 / hx2
                A[rx, uid(j, i - 1, 0)] = c11 / hx2
                A[rx, uid(j + 1, i, 0)] = mu / hy2
                A[rx, uid(j - 1, i, 0)] = mu / hy2
                A[rx, uid(j + 1, i + 1, 1)] = (lam + mu) / hxy4
                A[rx, uid(j + 1, i - 1, 1)] = -(lam + mu) / hxy4
                A[rx, uid(j - 1, i + 1, 1)] = -(lam + mu) / hxy4
                A[rx, uid(j - 1, i - 1, 1)] = (lam + mu) / hxy4
                b[rx] = beta_th * dth_dx[j, i]

                A[ry, uid(j, i, 1)] = -2.0 * mu / hx2 - 2.0 * c11 / hy2
                A[ry, uid(j, i + 1, 1)] = mu / hx2
                A[ry, uid(j, i - 1, 1)] = mu / hx2
                A[ry, uid(j + 1, i, 1)] = c11 / hy2
                A[ry, uid(j - 1, i, 1)] = c11 / hy2
                A[ry, uid(j + 1, i + 1, 0)] = (lam + mu) / hxy4
                A[ry, uid(j + 1, i - 1, 0)] = -(lam + mu) / hxy4
                A[ry, uid(j - 1, i + 1, 0)] = -(lam + mu) / hxy4
                A[ry, uid(j - 1, i - 1, 0)] = (lam + mu) / hxy4
                b[ry] = beta_th * dth_dy[j, i]

        u = spsolve(A.tocsr(), b)
        ux = u[0::2].reshape(ny, nx)
        uy = u[1::2].reshape(ny, nx)
        dux_dy, dux_dx = np.gradient(ux, self.hy, self.hx)
        duy_dy, duy_dx = np.gradient(uy, self.hy, self.hx)
        sxx = c11 * dux_dx + lam * duy_dy - beta_th * theta
        syy = lam * dux_dx + c11 * duy_dy - beta_th * theta
        szz = lam * (dux_dx + duy_dy) - beta_th * theta
        return (sxx + syy + szz) / 3.0

    def simulate_id(self, cond: OperatingCondition, coupling_np) -> float:
        sol = self.cfg["solver"]
        mat = self.cfg["material_sic"]
        biot = float(self.cfg["boundary_conditions"]["biot_heatsink"])
        steps = int(sol["steps"])
        dt = float(sol["end_time_nd"]) / steps

        vds_nd = cond.vds_V / self.scales.V0_V
        th_amb = (cond.tamb_K - self.scales.T0_K) / self.scales.T0_K
        theta = np.full((self.ny, self.nx), th_amb, dtype=float)
        sigma_h = np.zeros_like(theta)
        e_mag = np.zeros_like(theta)
        t_tract = cond.top_traction_MPa / float(self.cfg["device"]["sigma0_MPa"])

        for _ in range(steps):
            th_prev = theta.copy()
            for _ in range(int(sol["picard_iters"])):
                vth = float(mat["vth0_V"]) + float(mat["vth_temp_coeff_V_K"]) * self.scales.T0_K * theta
                ov = np.maximum((cond.vgs_V - vth) / self.scales.V0_V, 0.02)
                n_f = np.where(self.channel_region, 0.25 + 1.5 * ov, 1.0)
                mu_m = np.maximum(coupling_np(theta, sigma_h), 1e-3)
                vel_sat = 1.0 / np.sqrt(1.0 + (e_mag / self.scales.E_sat_nd) ** 2)
                sig = n_f * mu_m * vel_sat
                phi = self._solve_harmonic_electrical(sig, vds_nd)
                dphi_dy, dphi_dx = np.gradient(phi, self.hy, self.hx)
                e_mag = np.sqrt(dphi_dx ** 2 + dphi_dy ** 2 + 1e-16)
                q_j = self.scales.joule_scale * sig * (dphi_dx ** 2 + dphi_dy ** 2)
                theta = self._step_harmonic_thermal(th_prev, np.ones_like(theta), q_j, dt, th_amb, biot)
                sigma_h = self._solve_independent_mechanical(theta, cond.side_mode, t_tract)

        jy = sig[0, :] * (-(-3.0 * phi[0, :] + 4.0 * phi[1, :] - phi[2, :]) / (2.0 * self.hy))
        return float(np.trapezoid(jy, dx=self.hx))


def ingest_real_measurements(csv_path: str | Path) -> dict[str, Any]:
    """Validate and parse real SiC MOSFET measurements CSV (Vds, Id, Vgs, Tamb, T, time, mech, sd)."""
    path = Path(csv_path)
    if not path.exists():
        return {"real_data_validated": False, "status": "Measurement file not found."}
    required = {"device_id", "condition_id", "split", "time_s", "bias_V", "ambient_K", "channel", "value", "unit", "sd"}
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        fields = set(reader.fieldnames or [])
        if not required <= fields:
            raise ValueError(f"Missing required columns: {sorted(required - fields)}")
        rows = list(reader)
    if not rows:
        raise ValueError("Empty real measurement CSV.")
    is_demo = all(r["device_id"].startswith("demo") for r in rows)
    return {
        "real_data_validated": not is_demo,
        "n_rows": len(rows),
        "is_synthetic_template": is_demo,
        "status": "Synthetic template CSV only (no real hardware measurements)." if is_demo else "Ingested real measurement CSV.",
    }


def run_three_level_validation(cfg: dict[str, Any], real_csv_path: str | Path | None = None) -> dict[str, Any]:
    """Run Level 1 (Model A/B/AI Twin), Level 2 (Independent 3-physics SciPy FVM/Elasticity), and Level 3."""
    ds = generate_dataset(cfg, coupling_name="linear_interaction", noise_level=0.005, n_sensors=4)
    res = discover_coupling(
        cfg, ds, schedule="joint", stage_a_steps=2, stage_b_steps=6, lr=0.8, loss_weights=(0.05, 0.005, 1e-5)
    )
    lvl1_ai_nrmse = evaluate_regime_nrmse(cfg, ds, res, split="test_idx")

    # Compare against Model B (BASELINE) on the exact same regime split
    test_conds = [ds["observables"]["conditions"][int(k)] for k in ds["observables"]["test_idx"]]
    cmp_ab = compare_model_a_vs_b(cfg, model_b_type="BASELINE", conditions=test_conds)
    lvl1_model_b_nrmse = cmp_ab["discrepancy_b_vs_a"]["current_id_nrmse"]

    # Level 2: Independent 3-physics SciPy solver across two mesh sizes
    spec_a = get_model_spec("FULL", cfg)
    spec_b = get_model_spec("BASELINE", cfg)
    truth_np = lambda th, sh: spec_a.mu_fn(torch.as_tensor(th, dtype=torch.float64), torch.as_tensor(sh, dtype=torch.float64), torch.ones_like(torch.as_tensor(th, dtype=torch.float64))).numpy()
    b_np = lambda th, sh: spec_b.mu_fn(torch.as_tensor(th, dtype=torch.float64), torch.as_tensor(sh, dtype=torch.float64), torch.ones_like(torch.as_tensor(th, dtype=torch.float64))).numpy()
    ai_np = lambda th, sh: res.model(torch.as_tensor(th, dtype=torch.float64), torch.as_tensor(sh, dtype=torch.float64)).detach().numpy()

    l2_meshes = {}
    for n_mesh in (int(cfg["solver"]["nx"]), int(cfg["solver"]["nx"]) + 2):
        ind_solver = IndependentSiCSolver(cfg, nx=n_mesh, ny=n_mesh)
        y_a = np.array([ind_solver.simulate_id(c, truth_np) for c in test_conds])
        y_b = np.array([ind_solver.simulate_id(c, b_np) for c in test_conds])
        y_ai = np.array([ind_solver.simulate_id(c, ai_np) for c in test_conds])
        l2_meshes[f"{n_mesh}x{n_mesh}"] = {
            "ai_vs_model_a_nrmse": float(np.sqrt(np.mean((y_ai - y_a) ** 2)) / (np.sqrt(np.mean(y_a ** 2)) + 1e-8)),
            "model_b_vs_model_a_nrmse": float(np.sqrt(np.mean((y_b - y_a) ** 2)) / (np.sqrt(np.mean(y_a ** 2)) + 1e-8)),
        }

    lvl3_info = (
        ingest_real_measurements(real_csv_path)
        if real_csv_path is not None
        else {"real_data_validated": False, "status": "No real SiC MOSFET CSV provided; ingestion interface ready."}
    )

    first_mesh = next(iter(l2_meshes.values()))
    return {
        "level1_twin_unseen_nrmse": lvl1_ai_nrmse,
        "level1_model_b_unseen_nrmse": lvl1_model_b_nrmse,
        "level2_independent_solver_unseen_nrmse": first_mesh["ai_vs_model_a_nrmse"],
        "level2_by_mesh": l2_meshes,
        "level3": lvl3_info,
    }
