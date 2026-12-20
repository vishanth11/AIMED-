"""Module 1.4 / Phase 5: Hybrid sequential-joint discovery, composite loss, STLSQ, and subprocess PySR."""

from __future__ import annotations

from dataclasses import dataclass
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
import numpy as np
import sympy as sp
import torch
import torch.nn as nn
import torch.nn.functional as F

from .simulator import SiCMOSFETSimulator


class LearnableCoupling(nn.Module):
    """Interpretable polynomial basis + small neural residual with architectural positivity."""

    def __init__(self, hidden: int = 8, enforce_positive: bool = True, seed: int = 42) -> None:
        super().__init__()
        torch.manual_seed(seed)
        self.a1 = nn.Parameter(torch.tensor(0.0, dtype=torch.float64))
        self.a2 = nn.Parameter(torch.tensor(0.0, dtype=torch.float64))
        self.a3 = nn.Parameter(torch.tensor(0.0, dtype=torch.float64))
        self.net = nn.Sequential(
            nn.Linear(2, hidden, dtype=torch.float64),
            nn.Tanh(),
            nn.Linear(hidden, 1, dtype=torch.float64),
        )
        nn.init.zeros_(self.net[-1].weight)
        nn.init.zeros_(self.net[-1].bias)
        self.nn_scale = 0.02
        self.enforce_positive = enforce_positive

    def raw_response(self, theta: torch.Tensor, sigma_h: torch.Tensor, use_nn: bool = True) -> torch.Tensor:
        poly = 1.0 + self.a1 * theta + self.a2 * sigma_h + self.a3 * theta * sigma_h
        if not use_nn:
            return poly
        inp = torch.stack([theta.reshape(-1), sigma_h.reshape(-1)], dim=-1)
        res = self.net(inp).reshape(theta.shape)
        return poly + self.nn_scale * res

    def forward(
        self,
        theta: torch.Tensor,
        sigma_h: torch.Tensor,
        e_mag: torch.Tensor | None = None,
        use_nn: bool = True,
    ) -> torch.Tensor:
        raw = self.raw_response(theta, sigma_h, use_nn=use_nn)
        if self.enforce_positive:
            return 0.05 + F.softplus(raw - 0.05, beta=15.0)
        return raw


@dataclass
class DiscoveryResult:
    """Output from training and symbolic extraction."""

    schedule: str
    coeffs: dict[str, float]
    loss_history: list[float]
    pysindy_expr: sp.Expr
    pysr_expr: sp.Expr | None
    model: LearnableCoupling
    theta_range: tuple[float, float]
    sigma_range: tuple[float, float]
    n_evals: int = 0


def _composite_loss(
    sim: SiCMOSFETSimulator,
    model: LearnableCoupling,
    obs: dict[str, Any],
    idx: np.ndarray,
    use_nn: bool,
    weights: tuple[float, float, float],
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Compute L = L_data + l1*L_physics + l2*L_boundary + l3*L_sparsity."""
    l1, l2, l3 = weights
    conds = obs["conditions"]
    sensors = obs["sensors"]
    scales = obs["scales"]
    dtype = sim.dtype

    loss_data = torch.tensor(0.0, dtype=dtype)
    loss_bc = torch.tensor(0.0, dtype=dtype)
    th_all, sh_all = [], []

    biot = float(sim.cfg["boundary_conditions"]["biot_heatsink"])
    for k in idx:
        c = conds[int(k)]
        out = sim.simulate(
            vds_V=c.vds_V,
            vgs_V=c.vgs_V,
            tamb_K=c.tamb_K,
            coupling_fn=lambda th, sh, em: model(th, sh, em, use_nn=use_nn),
            sensor_coords=sensors,
            side_mode=c.side_mode,
            top_traction_MPa=c.top_traction_MPa,
        )
        t_id = torch.as_tensor(obs["obs_id"][int(k)], dtype=dtype)
        t_ts = torch.as_tensor(obs["obs_ts"][int(k)], dtype=dtype)
        l_id = torch.mean(((out.current_id - t_id) / scales["id"]) ** 2)
        l_ts = torch.mean(((out.temp_sensors - t_ts) / scales["ts"]) ** 2)
        l_c = l_id + l_ts
        if obs["obs_disp"] is not None:
            t_disp = torch.as_tensor(obs["obs_disp"][int(k)], dtype=dtype)
            l_c = l_c + 0.5 * torch.mean(((out.surface_disp_y - t_disp) / scales["disp"]) ** 2)
        loss_data = loss_data + l_c

        th_end = out.theta[-1]
        th_amb = (c.tamb_K - sim.scales.T0_K) / sim.scales.T0_K
        dth_dy_bot = (-3.0 * th_end[0, :] + 4.0 * th_end[1, :] - th_end[2, :]) / (2.0 * sim.hy)
        robin_res = -dth_dy_bot - biot * (th_end[0, :] - th_amb)
        loss_bc = loss_bc + torch.mean(robin_res ** 2)

        th_all.append(out.theta.detach())
        sh_all.append(out.sigma_h.detach())

    loss_data = loss_data / max(1, len(idx))
    loss_bc = loss_bc / max(1, len(idx))

    th_grid = torch.linspace(-0.05, 0.5, 9, dtype=dtype, requires_grad=True)
    sh_grid = torch.zeros_like(th_grid)
    mu_g = model(th_grid, sh_grid, use_nn=use_nn)
    dmu_dth = torch.autograd.grad(mu_g.sum(), th_grid, create_graph=True)[0]
    loss_phys = torch.mean(F.relu(dmu_dth) ** 2)

    l_sparse = torch.abs(model.a1) + torch.abs(model.a2) + torch.abs(model.a3)
    if use_nn:
        l_sparse = l_sparse + 0.25 * sum(torch.sum(p ** 2) for p in model.net.parameters())

    total = loss_data + l1 * loss_phys + l2 * loss_bc + l3 * l_sparse

    th_cat = torch.cat([t.reshape(-1) for t in th_all])
    sh_cat = torch.cat([s.reshape(-1) for s in sh_all])
    return total, th_cat, sh_cat


def extract_symbolic_pysindy(
    model: LearnableCoupling,
    theta_range: tuple[float, float],
    sigma_range: tuple[float, float],
    threshold: float = 0.03,
) -> sp.Expr:
    """Extract polynomial closed form via STLSQ (PySINDy-compatible sparse regression) + SymPy."""
    rng = np.random.default_rng(0)
    th = rng.uniform(theta_range[0], theta_range[1], 200)
    sh = rng.uniform(sigma_range[0], sigma_range[1], 200)
    with torch.no_grad():
        y = model(torch.tensor(th, dtype=torch.float64), torch.tensor(sh, dtype=torch.float64)).numpy()

    X_lib = np.column_stack([np.ones_like(th), th, sh, th * sh, th ** 2, sh ** 2])
    w = np.linalg.lstsq(X_lib, y, rcond=None)[0]
    for _ in range(5):
        mask = np.abs(w) >= threshold
        if not np.any(mask):
            mask[0] = True
        w_new = np.zeros_like(w)
        w_new[mask] = np.linalg.lstsq(X_lib[:, mask], y, rcond=None)[0]
        w = w_new

    theta_s, sigma_s = sp.symbols("theta sigma")
    basis = [sp.Integer(1), theta_s, sigma_s, theta_s * sigma_s, theta_s ** 2, sigma_s ** 2]
    expr = sum(sp.Float(round(float(coef), 4)) * term for coef, term in zip(w, basis) if abs(coef) >= threshold)
    return sp.simplify(expr)


def extract_symbolic_pysr(
    model: LearnableCoupling,
    theta_range: tuple[float, float],
    sigma_range: tuple[float, float],
    niterations: int = 20,
    seed: int = 42,
    timeout_s: int = 180,
) -> sp.Expr | None:
    """Extract closed form via PySR in an isolated subprocess (prevents torch/juliacall conflicts)."""
    rng = np.random.default_rng(seed)
    th = rng.uniform(theta_range[0], theta_range[1], 180)
    sh = rng.uniform(sigma_range[0], sigma_range[1], 180)
    with torch.no_grad():
        y = model(torch.tensor(th, dtype=torch.float64), torch.tensor(sh, dtype=torch.float64)).numpy()
    X = np.column_stack([th, sh])

    with tempfile.TemporaryDirectory() as td:
        in_npz = Path(td) / "pysr_in.npz"
        out_json = Path(td) / "pysr_out.json"
        np.savez(in_npz, X=X, y=y, niterations=np.array([niterations]), seed=np.array([seed]))
        proc = subprocess.run(
            [sys.executable, "-m", "aimed.pysr_worker", str(in_npz), str(out_json)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0 or not out_json.exists():
            return None
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        return sp.simplify(sp.sympify(payload["expr"]))


def extract_symbolic_pysr_detailed(
    model: LearnableCoupling,
    theta_range: tuple[float, float],
    sigma_range: tuple[float, float],
    niterations: int = 20,
    seed: int = 42,
    parsimony: float = 0.0032,
    maxsize: int = 14,
    complexity_penalty: float = 0.002,
    timeout_s: int = 180,
) -> dict[str, Any]:
    """Run isolated PySR and select expression via complexity-penalized held-out validation."""
    rng = np.random.default_rng(seed)
    th_all = rng.uniform(theta_range[0], theta_range[1], 240)
    sh_all = rng.uniform(sigma_range[0], sigma_range[1], 240)
    with torch.no_grad():
        y_all = model(torch.tensor(th_all, dtype=torch.float64), torch.tensor(sh_all, dtype=torch.float64)).numpy()
    X_tr, y_tr = np.column_stack([th_all[:180], sh_all[:180]]), y_all[:180]
    th_va, sh_va, y_va = th_all[180:], sh_all[180:], y_all[180:]

    with tempfile.TemporaryDirectory() as td:
        in_npz = Path(td) / "pysr_in.npz"
        out_json = Path(td) / "pysr_out.json"
        np.savez(
            in_npz,
            X=X_tr,
            y=y_tr,
            niterations=np.array([niterations]),
            seed=np.array([seed]),
            parsimony=np.array([parsimony]),
            maxsize=np.array([maxsize]),
        )
        proc = subprocess.run(
            [sys.executable, "-m", "aimed.pysr_worker", str(in_npz), str(out_json)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        if proc.returncode != 0 or not out_json.exists():
            return {"success": False, "seed": seed, "error": proc.stderr[-300:] if proc.stderr else "PySR failed"}
        payload = json.loads(out_json.read_text(encoding="utf-8"))

    theta_s, sigma_s = sp.symbols("theta sigma")
    best_expr = sp.simplify(sp.sympify(payload["expr"]))
    best_val_score = float("inf")
    best_val_rmse = float("nan")
    best_complexity = 0
    scored_candidates = []

    for c in payload.get("candidates", []):
        try:
            expr_c = sp.simplify(sp.sympify(c["equation"]))
            fn = sp.lambdify((theta_s, sigma_s), expr_c, "numpy")
            pred_va = np.asarray(fn(th_va, sh_va), dtype=float)
            if pred_va.ndim == 0:
                pred_va = np.full_like(y_va, float(pred_va))
            val_rmse = float(np.sqrt(np.mean((pred_va - y_va) ** 2)))
            penalized = val_rmse + complexity_penalty * float(c["complexity"])
            scored_candidates.append({**c, "val_rmse": val_rmse, "penalized_score": penalized})
            if np.isfinite(penalized) and penalized < best_val_score:
                best_val_score = penalized
                best_val_rmse = val_rmse
                best_expr = expr_c
                best_complexity = int(c["complexity"])
        except Exception:
            continue

    return {
        "success": True,
        "seed": seed,
        "expr": str(best_expr),
        "raw_expr": payload.get("expr"),
        "complexity": best_complexity,
        "val_rmse": best_val_rmse,
        "penalized_score": best_val_score if np.isfinite(best_val_score) else None,
        "versions": payload.get("versions", {}),
        "search_params": payload.get("search_params", {}),
        "n_candidates": len(scored_candidates),
    }


def discover_coupling(
    cfg: dict[str, Any],
    dataset: dict[str, Any],
    schedule: str = "hybrid",
    stage_a_steps: int = 3,
    stage_b_steps: int = 8,
    lr: float = 0.8,
    loss_weights: tuple[float, float, float] = (0.05, 0.005, 1e-5),
    use_pysr: bool = False,
    enforce_positive: bool = True,
    optimizer: str = "lbfgs",
    pysr_iterations: int = 20,
) -> DiscoveryResult:
    """Run repaired hybrid sequential-joint, pure staged, or pure joint discovery."""
    obs = dataset["observables"]
    train_idx = obs["train_idx"]
    conds = obs["conditions"]
    # Stage A uses low-stress free-BC subset when available to avoid stress bias on a1
    free_train = np.array([k for k in train_idx if conds[int(k)].side_mode == "free"], dtype=int)
    stage_a_idx = free_train if len(free_train) >= 2 else train_idx

    sim = SiCMOSFETSimulator(cfg)
    model = LearnableCoupling(hidden=8, enforce_positive=enforce_positive, seed=cfg["seed"])
    history: list[float] = []
    th_range = (-0.05, 0.35)
    sh_range = (-0.5, 0.5)
    eval_counter = 0

    def run_opt(params: list[nn.Parameter], idx_sub: np.ndarray, steps: int, use_nn: bool) -> None:
        nonlocal th_range, sh_range, eval_counter
        if steps <= 0:
            return
        if optimizer == "lbfgs":
            # Adam warm-start (4 steps) followed by L-BFGS polish with sufficient max_eval
            adam = torch.optim.Adam(params, lr=0.10)
            for _ in range(min(4, steps + 2)):
                adam.zero_grad()
                loss, th_cat, sh_cat = _composite_loss(
                    sim, model, obs, idx_sub, use_nn=use_nn, weights=loss_weights
                )
                loss.backward()
                adam.step()
                eval_counter += 1
                history.append(float(loss.item()))
                th_range = (float(th_cat.min().item()), float(th_cat.max().item()))
                sh_range = (float(sh_cat.min().item()), float(sh_cat.max().item()))

            opt = torch.optim.LBFGS(params, lr=min(lr, 0.8), max_iter=6, max_eval=10, history_size=10)
            for _ in range(steps):
                def closure() -> torch.Tensor:
                    nonlocal th_range, sh_range, eval_counter
                    opt.zero_grad()
                    loss, th_cat, sh_cat = _composite_loss(
                        sim, model, obs, idx_sub, use_nn=use_nn, weights=loss_weights
                    )
                    loss.backward()
                    eval_counter += 1
                    th_range = (float(th_cat.min().item()), float(th_cat.max().item()))
                    sh_range = (float(sh_cat.min().item()), float(sh_cat.max().item()))
                    return loss

                loss_val = opt.step(closure)
                history.append(float(loss_val.item()))
        else:
            opt_a = torch.optim.Adam(params, lr=lr)
            for _ in range(steps):
                opt_a.zero_grad()
                loss, th_cat, sh_cat = _composite_loss(
                    sim, model, obs, idx_sub, use_nn=use_nn, weights=loss_weights
                )
                loss.backward()
                opt_a.step()
                eval_counter += 1
                history.append(float(loss.item()))
                th_range = (float(th_cat.min().item()), float(th_cat.max().item()))
                sh_range = (float(sh_cat.min().item()), float(sh_cat.max().item()))

    if schedule == "hybrid":
        # Stage A: fit thermal term a1 on free-BC subset, then Stage B: jointly optimize polynomial + small NN
        run_opt([model.a1], stage_a_idx, max(1, stage_a_steps), use_nn=False)
        run_opt([model.a1, model.a2, model.a3], train_idx, max(2, stage_b_steps - 2), use_nn=False)
        run_opt(list(model.parameters()), train_idx, 2, use_nn=True)
    elif schedule == "staged":
        run_opt([model.a1], stage_a_idx, max(1, stage_a_steps), use_nn=False)
        model.a1.requires_grad_(False)
        run_opt([model.a2, model.a3, *model.net.parameters()], train_idx, stage_b_steps, use_nn=True)
        model.a1.requires_grad_(True)
    elif schedule == "joint":
        run_opt([model.a1, model.a2, model.a3], train_idx, max(2, stage_a_steps + stage_b_steps - 2), use_nn=False)
        run_opt(list(model.parameters()), train_idx, 2, use_nn=True)
    else:
        raise ValueError(f"Unknown schedule: {schedule}")

    pysindy_expr = extract_symbolic_pysindy(model, th_range, sh_range)
    pysr_expr = (
        extract_symbolic_pysr(model, th_range, sh_range, niterations=pysr_iterations, seed=int(cfg["seed"]))
        if use_pysr
        else None
    )

    return DiscoveryResult(
        schedule=schedule,
        coeffs={
            "a1": float(model.a1.item()),
            "a2": float(model.a2.item()),
            "a3": float(model.a3.item()),
        },
        loss_history=history,
        pysindy_expr=pysindy_expr,
        pysr_expr=pysr_expr,
        model=model,
        theta_range=th_range,
        sigma_range=sh_range,
        n_evals=eval_counter,
    )
