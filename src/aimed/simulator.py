"""Differentiable 2D electro-thermo-mechanical SiC MOSFET simulator in PyTorch."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol
import torch

from .config import SiCScales, compute_scales


class CouplingLaw(Protocol):
    """Callable mapping (theta, sigma_h, e_mag) -> mobility multiplier > 0."""

    def __call__(
        self,
        theta: torch.Tensor,
        sigma_h: torch.Tensor,
        e_mag: torch.Tensor,
    ) -> torch.Tensor: ...


@dataclass
class SimulationOutput:
    """Standardized physical fields, observables, boundary residuals, and solver diagnostics."""

    current_id: torch.Tensor                  # [steps] drain current (nd)
    temp_sensors: torch.Tensor                # [steps, n_sensors] temperature sensors (nd theta)
    surface_disp_y: torch.Tensor              # [steps, nx] top surface y-displacement (nd)
    phi: torch.Tensor                         # [steps, ny, nx] electrostatic potential (nd)
    ex: torch.Tensor                          # [steps, ny, nx] electric field x (nd)
    ey: torch.Tensor                          # [steps, ny, nx] electric field y (nd)
    e_mag: torch.Tensor                       # [steps, ny, nx] |E| (nd)
    jx: torch.Tensor                          # [steps, ny, nx] current density x (nd)
    jy: torch.Tensor                          # [steps, ny, nx] current density y (nd)
    space_charge_nd: torch.Tensor             # [steps, ny, nx] -div(eps_r * grad phi)
    theta: torch.Tensor                       # [steps, ny, nx] dimensionless temperature (T-T0)/T0
    q_joule: torch.Tensor                     # [steps, ny, nx] Joule heating source (nd)
    k_eff: torch.Tensor                       # [steps, ny, nx] thermal conductivity multiplier
    ux: torch.Tensor                          # [steps, ny, nx] x-displacement (nd)
    uy: torch.Tensor                          # [steps, ny, nx] y-displacement (nd)
    sxx: torch.Tensor                         # [steps, ny, nx] sigma_xx (nd)
    syy: torch.Tensor                         # [steps, ny, nx] sigma_yy (nd)
    sxy: torch.Tensor                         # [steps, ny, nx] sigma_xy (nd)
    szz: torch.Tensor                         # [steps, ny, nx] plane-strain sigma_zz (nd)
    sigma_h: torch.Tensor                     # [steps, ny, nx] hydrostatic stress (sxx+syy+szz)/3 (nd)
    mu_eff: torch.Tensor                      # [steps, ny, nx] effective mobility multiplier
    boundary_residuals: dict[str, float]      # Robin flux, electrical power consistency
    diagnostics: dict[str, Any]               # continuity, energy, force equilibrium, picard residual, converged


def default_baseline_mobility(
    theta: torch.Tensor,
    sigma_h: torch.Tensor,
    e_mag: torch.Tensor,
    gamma_T: float = 1.8,
) -> torch.Tensor:
    """Baseline 4H-SiC phonon-limited mobility (T/T0)^(-gamma_T) with positivity guard."""
    t_ratio = torch.clamp(1.0 + theta, min=0.25)
    return torch.pow(t_ratio, -gamma_T)


def _grad_2d(field: torch.Tensor, hx: float, hy: float) -> tuple[torch.Tensor, torch.Tensor]:
    """Second-order central gradient on interior, second-order one-sided on boundaries."""
    dfdx = torch.zeros_like(field)
    dfdy = torch.zeros_like(field)

    dfdx[:, 1:-1] = (field[:, 2:] - field[:, :-2]) / (2.0 * hx)
    dfdx[:, 0] = (-3.0 * field[:, 0] + 4.0 * field[:, 1] - field[:, 2]) / (2.0 * hx)
    dfdx[:, -1] = (3.0 * field[:, -1] - 4.0 * field[:, -2] + field[:, -3]) / (2.0 * hx)

    dfdy[1:-1, :] = (field[2:, :] - field[:-2, :]) / (2.0 * hy)
    dfdy[0, :] = (-3.0 * field[0, :] + 4.0 * field[1, :] - field[2, :]) / (2.0 * hy)
    dfdy[-1, :] = (3.0 * field[-1, :] - 4.0 * field[-2, :] + field[-3, :]) / (2.0 * hy)
    return dfdx, dfdy


class SiCMOSFETSimulator:
    """End-to-end differentiable 2D electro-thermo-mechanical solver for 4H-SiC MOSFET."""

    def __init__(self, cfg: dict, nx: int | None = None, ny: int | None = None) -> None:
        self.cfg = cfg
        self.scales: SiCScales = compute_scales(cfg)
        self.dtype = torch.float64 if cfg.get("dtype", "float64") == "float64" else torch.float32

        sol = cfg["solver"]
        dev = cfg["device"]
        self.nx = int(nx if nx is not None else sol["nx"])
        self.ny = int(ny if ny is not None else sol["ny"])
        self.lx_nd = float(dev["lx_um"]) / float(dev["ly_um"])
        self.ly_nd = 1.0
        self.hx = self.lx_nd / (self.nx - 1)
        self.hy = self.ly_nd / (self.ny - 1)

        xs = torch.linspace(0.0, self.lx_nd, self.nx, dtype=self.dtype)
        ys = torch.linspace(0.0, self.ly_nd, self.ny, dtype=self.dtype)
        self.yy, self.xx = torch.meshgrid(ys, xs, indexing="ij")

        ch_w = float(dev["channel_width_frac"]) * self.lx_nd
        ch_d = float(dev["channel_depth_frac"]) * self.ly_nd
        self.source_mask_top = self.xx[-1, :] <= ch_w + 1e-12
        self.channel_region = (self.xx <= ch_w + 1e-12) & (self.yy >= self.ly_nd - ch_d - 1e-12)
        self.drift_region = ~self.channel_region

        # Precompute stencil indices for vectorized matrix assembly
        self._init_stencil_indices()
        self._mech_lu_cache: dict[str, tuple[torch.Tensor, torch.Tensor]] = {}

    def _idx(self, j: int, i: int) -> int:
        return j * self.nx + i

    def _init_stencil_indices(self) -> None:
        nx, ny = self.nx, self.ny
        jj, ii = torch.meshgrid(
            torch.arange(ny, dtype=torch.long),
            torch.arange(nx, dtype=torch.long),
            indexing="ij",
        )
        self._grid_rows = jj * nx + ii
        self._i_l = torch.where(ii > 0, ii - 1, ii + 1)
        self._i_r = torch.where(ii < nx - 1, ii + 1, ii - 1)
        self._j_d = torch.where(jj > 0, jj - 1, jj + 1)
        self._j_u = torch.where(jj < ny - 1, jj + 1, jj - 1)

        self._bnd_mask = (jj == 0) | (jj == ny - 1) | (ii == 0) | (ii == nx - 1)
        elec_dir = torch.zeros((ny, nx), dtype=torch.bool)
        elec_dir[0, :] = True
        elec_dir[-1, self.source_mask_top] = True
        self._elec_dir_mask = elec_dir

    def _assemble_scalar_elliptic(
        self,
        D: torch.Tensor,
        dir_mask: torch.Tensor,
        diag_extra: torch.Tensor | float = 0.0,
        robin_bottom_mask: torch.Tensor | None = None,
        robin_diag_add: float = 0.0,
    ) -> torch.Tensor:
        """Vectorized assembly of -div(D grad u) + diag_extra*u with Dirichlet/Neumann/Robin BCs."""
        ny, nx = self.ny, self.nx
        n_tot = ny * nx
        hx2, hy2 = self.hx * self.hx, self.hy * self.hy

        jj = torch.arange(ny, dtype=torch.long, device=D.device)[:, None].expand(ny, nx)
        ii = torch.arange(nx, dtype=torch.long, device=D.device)[None, :].expand(ny, nx)
        il = self._i_l.to(D.device)
        ir = self._i_r.to(D.device)
        jd = self._j_d.to(D.device)
        ju = self._j_u.to(D.device)

        D_l = 0.5 * (D + D[jj, il])
        D_r = 0.5 * (D + D[jj, ir])
        D_d = 0.5 * (D + D[jd, ii])
        D_u = 0.5 * (D + D[ju, ii])

        if robin_bottom_mask is not None:
            # At j=0 Robin node, ghost-reflected D_d is D_c and diagonal gets +robin_diag_add
            D_d = torch.where(robin_bottom_mask, D, D_d)

        active = ~dir_mask
        rows_act = self._grid_rows[active]
        col_c = rows_act
        col_l = (jj * nx + il)[active]
        col_r = (jj * nx + ir)[active]
        col_d = (jd * nx + ii)[active]
        col_u = (ju * nx + ii)[active]

        diag_act = (D_l + D_r)[active] / hx2 + (D_d + D_u)[active] / hy2 + (
            diag_extra[active] if isinstance(diag_extra, torch.Tensor) else diag_extra
        )
        if robin_bottom_mask is not None:
            diag_act = diag_act + torch.where(robin_bottom_mask[active], robin_diag_add, 0.0)

        rows_dir = self._grid_rows[dir_mask]
        all_rows = torch.cat([rows_dir, rows_act, rows_act, rows_act, rows_act, rows_act])
        all_cols = torch.cat([rows_dir, col_c, col_l, col_r, col_d, col_u])
        all_vals = torch.cat([
            torch.ones(rows_dir.numel(), dtype=self.dtype, device=D.device),
            diag_act,
            -D_l[active] / hx2,
            -D_r[active] / hx2,
            -D_d[active] / hy2,
            -D_u[active] / hy2,
        ])
        A = torch.zeros((n_tot, n_tot), dtype=self.dtype, device=D.device)
        return A.index_put((all_rows, all_cols), all_vals, accumulate=True)

    def solve_electrical(
        self,
        sigma_eff: torch.Tensor,
        vds_nd: torch.Tensor | float,
        rhs: torch.Tensor | None = None,
        dirichlet_all: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Solve -div(sigma_eff * grad phi) = rhs with source=0, drain=vds_nd, rest Neumann=0."""
        ny, nx = self.ny, self.nx
        dev = sigma_eff.device
        if dirichlet_all is not None:
            dir_mask = self._bnd_mask.to(dev)
            b = torch.zeros((ny, nx), dtype=self.dtype, device=dev) if rhs is None else rhs.clone()
            b = torch.where(dir_mask, dirichlet_all, b)
        else:
            dir_mask = self._elec_dir_mask.to(dev)
            b = torch.zeros((ny, nx), dtype=self.dtype, device=dev) if rhs is None else rhs.clone()
            b[0, :] = vds_nd
            b[-1, self.source_mask_top] = 0.0

        A = self._assemble_scalar_elliptic(sigma_eff, dir_mask)
        phi_flat = torch.linalg.solve(A, b.reshape(-1))
        return phi_flat.reshape(ny, nx)

    def compute_space_charge(self, phi: torch.Tensor) -> torch.Tensor:
        """Compute implied dimensionless Poisson space-charge density -div(eps_r * grad phi)."""
        dphi_dx, dphi_dy = _grad_2d(phi, self.hx, self.hy)
        d2x, _ = _grad_2d(dphi_dx, self.hx, self.hy)
        _, d2y = _grad_2d(dphi_dy, self.hx, self.hy)
        return -self.scales.eps_r * (d2x + d2y)

    def step_thermal(
        self,
        theta_prev: torch.Tensor,
        k_field: torch.Tensor,
        q_joule: torch.Tensor,
        dt: float,
        theta_amb: torch.Tensor | float,
        biot: float,
        rhs_extra: torch.Tensor | None = None,
        dirichlet_all: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Backward-Euler step: (theta - theta_prev)/dt - div(k grad theta) = q_joule + rhs_extra."""
        ny, nx = self.ny, self.nx
        dev = theta_prev.device
        b = theta_prev / dt + q_joule
        if rhs_extra is not None:
            b = b + rhs_extra

        if dirichlet_all is not None:
            dir_mask = self._bnd_mask.to(dev)
            b = torch.where(dir_mask, dirichlet_all, b)
            A = self._assemble_scalar_elliptic(k_field, dir_mask, diag_extra=1.0 / dt)
        else:
            dir_mask = torch.zeros((ny, nx), dtype=torch.bool, device=dev)
            robin_mask = torch.zeros((ny, nx), dtype=torch.bool, device=dev)
            robin_mask[0, :] = True
            b[0, :] = b[0, :] + (2.0 * biot / self.hy) * theta_amb
            A = self._assemble_scalar_elliptic(
                k_field,
                dir_mask,
                diag_extra=1.0 / dt,
                robin_bottom_mask=robin_mask,
                robin_diag_add=2.0 * biot / self.hy,
            )

        theta_flat = torch.linalg.solve(A, b.reshape(-1))
        return theta_flat.reshape(ny, nx)

    def _build_mechanical_matrix(self, side_mode: str, dirichlet_override: bool, device: torch.device) -> torch.Tensor:
        """Assemble constant 2D plane-strain linear elasticity operator."""
        ny, nx = self.ny, self.nx
        n_tot = 2 * ny * nx
        lam = self.scales.lambda_nd
        mu = self.scales.shear_nd
        c11 = lam + 2.0 * mu
        hx, hy = self.hx, self.hy
        hx2, hy2, hxy4 = hx * hx, hy * hy, 4.0 * hx * hy

        A = torch.zeros((n_tot, n_tot), dtype=self.dtype, device=device)

        def u_idx(j: int, i: int, comp: int) -> int:
            return 2 * self._idx(j, i) + comp

        for j in range(ny):
            for i in range(nx):
                rx = u_idx(j, i, 0)
                ry = u_idx(j, i, 1)
                if dirichlet_override and (j == 0 or j == ny - 1 or i == 0 or i == nx - 1):
                    A[rx, rx] = 1.0
                    A[ry, ry] = 1.0
                    continue
                if j == 0:
                    A[rx, rx] = 1.0
                    A[ry, ry] = 1.0
                    continue
                if j == ny - 1:
                    A[rx, u_idx(j, i, 0)] += 3.0 * mu / (2.0 * hy)
                    A[rx, u_idx(j - 1, i, 0)] += -4.0 * mu / (2.0 * hy)
                    A[rx, u_idx(j - 2, i, 0)] += 1.0 * mu / (2.0 * hy)
                    if i == 0:
                        A[rx, u_idx(j, 0, 1)] += -3.0 * mu / (2.0 * hx)
                        A[rx, u_idx(j, 1, 1)] += 4.0 * mu / (2.0 * hx)
                        A[rx, u_idx(j, 2, 1)] += -1.0 * mu / (2.0 * hx)
                    elif i == nx - 1:
                        A[rx, u_idx(j, i, 1)] += 3.0 * mu / (2.0 * hx)
                        A[rx, u_idx(j, i - 1, 1)] += -4.0 * mu / (2.0 * hx)
                        A[rx, u_idx(j, i - 2, 1)] += 1.0 * mu / (2.0 * hx)
                    else:
                        A[rx, u_idx(j, i + 1, 1)] += mu / (2.0 * hx)
                        A[rx, u_idx(j, i - 1, 1)] += -mu / (2.0 * hx)

                    A[ry, u_idx(j, i, 1)] += 3.0 * c11 / (2.0 * hy)
                    A[ry, u_idx(j - 1, i, 1)] += -4.0 * c11 / (2.0 * hy)
                    A[ry, u_idx(j - 2, i, 1)] += 1.0 * c11 / (2.0 * hy)
                    if i == 0:
                        A[ry, u_idx(j, 0, 0)] += -3.0 * lam / (2.0 * hx)
                        A[ry, u_idx(j, 1, 0)] += 4.0 * lam / (2.0 * hx)
                        A[ry, u_idx(j, 2, 0)] += -1.0 * lam / (2.0 * hx)
                    elif i == nx - 1:
                        A[ry, u_idx(j, i, 0)] += 3.0 * lam / (2.0 * hx)
                        A[ry, u_idx(j, i - 1, 0)] += -4.0 * lam / (2.0 * hx)
                        A[ry, u_idx(j, i - 2, 0)] += 1.0 * lam / (2.0 * hx)
                    else:
                        A[ry, u_idx(j, i + 1, 0)] += lam / (2.0 * hx)
                        A[ry, u_idx(j, i - 1, 0)] += -lam / (2.0 * hx)
                    continue
                if i == 0 or i == nx - 1:
                    if side_mode == "clamped":
                        A[rx, rx] = 1.0
                        A[ry, ry] = 1.0
                    else:
                        sgn = -1.0 if i == 0 else 1.0
                        i1 = 1 if i == 0 else nx - 2
                        i2 = 2 if i == 0 else nx - 3
                        A[rx, u_idx(j, i, 0)] += sgn * 3.0 * c11 / (2.0 * hx)
                        A[rx, u_idx(j, i1, 0)] += -sgn * 4.0 * c11 / (2.0 * hx)
                        A[rx, u_idx(j, i2, 0)] += sgn * 1.0 * c11 / (2.0 * hx)
                        A[rx, u_idx(j + 1, i, 1)] += lam / (2.0 * hy)
                        A[rx, u_idx(j - 1, i, 1)] += -lam / (2.0 * hy)

                        A[ry, u_idx(j, i, 1)] += sgn * 3.0 * mu / (2.0 * hx)
                        A[ry, u_idx(j, i1, 1)] += -sgn * 4.0 * mu / (2.0 * hx)
                        A[ry, u_idx(j, i2, 1)] += sgn * 1.0 * mu / (2.0 * hx)
                        A[ry, u_idx(j + 1, i, 0)] += mu / (2.0 * hy)
                        A[ry, u_idx(j - 1, i, 0)] += -mu / (2.0 * hy)
                    continue

                A[rx, u_idx(j, i, 0)] = -2.0 * c11 / hx2 - 2.0 * mu / hy2
                A[rx, u_idx(j, i + 1, 0)] = c11 / hx2
                A[rx, u_idx(j, i - 1, 0)] = c11 / hx2
                A[rx, u_idx(j + 1, i, 0)] = mu / hy2
                A[rx, u_idx(j - 1, i, 0)] = mu / hy2
                A[rx, u_idx(j + 1, i + 1, 1)] = (lam + mu) / hxy4
                A[rx, u_idx(j + 1, i - 1, 1)] = -(lam + mu) / hxy4
                A[rx, u_idx(j - 1, i + 1, 1)] = -(lam + mu) / hxy4
                A[rx, u_idx(j - 1, i - 1, 1)] = (lam + mu) / hxy4

                A[ry, u_idx(j, i, 1)] = -2.0 * mu / hx2 - 2.0 * c11 / hy2
                A[ry, u_idx(j, i + 1, 1)] = mu / hx2
                A[ry, u_idx(j, i - 1, 1)] = mu / hx2
                A[ry, u_idx(j + 1, i, 1)] = c11 / hy2
                A[ry, u_idx(j - 1, i, 1)] = c11 / hy2
                A[ry, u_idx(j + 1, i + 1, 0)] = (lam + mu) / hxy4
                A[ry, u_idx(j + 1, i - 1, 0)] = -(lam + mu) / hxy4
                A[ry, u_idx(j - 1, i + 1, 0)] = -(lam + mu) / hxy4
                A[ry, u_idx(j - 1, i - 1, 0)] = (lam + mu) / hxy4
        return A

    def _get_mechanical_lu(self, side_mode: str, dirichlet_override: bool, device: torch.device) -> tuple[torch.Tensor, torch.Tensor]:
        key = f"{side_mode}_{dirichlet_override}_{device}"
        if key not in self._mech_lu_cache:
            A_m = self._build_mechanical_matrix(side_mode, dirichlet_override, device)
            self._mech_lu_cache[key] = torch.linalg.lu_factor(A_m)
        return self._mech_lu_cache[key]

    def solve_mechanical_full(
        self,
        theta: torch.Tensor,
        side_mode: str = "free",
        side_clamp_strain: float = 0.0,
        top_traction: float = 0.0,
        rhs_fx: torch.Tensor | None = None,
        rhs_fy: torch.Tensor | None = None,
        dirichlet_ux: torch.Tensor | None = None,
        dirichlet_uy: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor]:
        """Solve 2D plane-strain thermo-elasticity using cached LU; return displacements and full stress tensor."""
        ny, nx = self.ny, self.nx
        lam = self.scales.lambda_nd
        mu = self.scales.shear_nd
        c11 = lam + 2.0 * mu
        beta_th = (3.0 * lam + 2.0 * mu) * self.scales.alpha_th_nd

        dth_dx, dth_dy = _grad_2d(theta, self.hx, self.hy)
        bx = beta_th * dth_dx - (rhs_fx if rhs_fx is not None else 0.0)
        by = beta_th * dth_dy - (rhs_fy if rhs_fy is not None else 0.0)

        dir_override = (dirichlet_ux is not None) and (dirichlet_uy is not None)
        if dir_override:
            bm = self._bnd_mask.to(theta.device)
            bx = torch.where(bm, dirichlet_ux, bx)
            by = torch.where(bm, dirichlet_uy, by)
        else:
            bx[0, :] = 0.0
            by[0, :] = 0.0
            bx[-1, :] = 0.0
            by[-1, :] = top_traction + beta_th * theta[-1, :]
            if side_mode == "clamped":
                bx[1:-1, 0] = side_clamp_strain * (self.xx[1:-1, 0] - 0.5 * self.lx_nd)
                bx[1:-1, -1] = side_clamp_strain * (self.xx[1:-1, -1] - 0.5 * self.lx_nd)
                by[1:-1, 0] = 0.0
                by[1:-1, -1] = 0.0
            else:
                bx[1:-1, 0] = beta_th * theta[1:-1, 0]
                bx[1:-1, -1] = beta_th * theta[1:-1, -1]
                by[1:-1, 0] = 0.0
                by[1:-1, -1] = 0.0

        b = torch.stack([bx, by], dim=-1).reshape(-1, 1)
        lu, pivots = self._get_mechanical_lu(side_mode, dir_override, theta.device)
        u_flat = torch.linalg.lu_solve(lu, pivots, b).reshape(-1)
        ux = u_flat[0::2].reshape(ny, nx)
        uy = u_flat[1::2].reshape(ny, nx)

        dux_dx, dux_dy = _grad_2d(ux, self.hx, self.hy)
        duy_dx, duy_dy = _grad_2d(uy, self.hx, self.hy)
        sxx = c11 * dux_dx + lam * duy_dy - beta_th * theta
        syy = lam * dux_dx + c11 * duy_dy - beta_th * theta
        sxy = mu * (dux_dy + duy_dx)
        # Plane-strain out-of-plane stress (eps_zz = 0): sigma_zz = lam*(eps_xx + eps_yy) - beta_th*theta
        szz = lam * (dux_dx + duy_dy) - beta_th * theta
        sigma_h = (sxx + syy + szz) / 3.0
        return {
            "ux": ux,
            "uy": uy,
            "sxx": sxx,
            "syy": syy,
            "sxy": sxy,
            "szz": szz,
            "sigma_h": sigma_h,
        }

    def solve_mechanical(
        self,
        theta: torch.Tensor,
        side_mode: str = "free",
        side_clamp_strain: float = 0.0,
        top_traction: float = 0.0,
        rhs_fx: torch.Tensor | None = None,
        rhs_fy: torch.Tensor | None = None,
        dirichlet_ux: torch.Tensor | None = None,
        dirichlet_uy: torch.Tensor | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        """Backward-compatible wrapper returning (ux, uy, sigma_h)."""
        res = self.solve_mechanical_full(
            theta, side_mode, side_clamp_strain, top_traction, rhs_fx, rhs_fy, dirichlet_ux, dirichlet_uy
        )
        return res["ux"], res["uy"], res["sigma_h"]

    def _effective_conductivity(
        self,
        theta: torch.Tensor,
        sigma_h: torch.Tensor,
        e_mag: torch.Tensor,
        vgs_V: float,
        coupling_fn: CouplingLaw,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        mat = self.cfg["material_sic"]
        vth = float(mat["vth0_V"]) + float(mat["vth_temp_coeff_V_K"]) * self.scales.T0_K * theta
        overdrive = torch.clamp((vgs_V - vth) / self.scales.V0_V, min=0.02)
        n_ch = 0.25 + 1.5 * overdrive
        dop_ratio = max(0.1, min(10.0, float(self.cfg["device"].get("drift_dop_cm3", 1e16)) / 1e16))
        mu0_ratio = max(0.05, min(20.0, float(mat.get("mu0_cm2_Vs", 950.0)) / 950.0))
        n_field = torch.where(self.channel_region, n_ch, torch.full_like(theta, dop_ratio))

        mu_mult = torch.clamp(coupling_fn(theta, sigma_h, e_mag), min=1e-3) * mu0_ratio
        vel_sat = 1.0 / torch.sqrt(1.0 + (e_mag / self.scales.E_sat_nd) ** 2)
        sigma_eff = n_field * mu_mult * vel_sat
        return sigma_eff, mu_mult

    def simulate(
        self,
        vds_V: float | torch.Tensor,
        vgs_V: float = 12.0,
        tamb_K: float = 300.0,
        coupling_fn: CouplingLaw | None = None,
        k_fn: Callable[[torch.Tensor], torch.Tensor] | None = None,
        sensor_coords: list[tuple[int, int]] | None = None,
        side_mode: str | None = None,
        side_clamp_strain: float | None = None,
        top_traction_MPa: float | None = None,
        biot: float | None = None,
        power_off_after_step: int | None = None,
    ) -> SimulationOutput:
        """Run coupled transient electro-thermo-mechanical simulation."""
        sol = self.cfg["solver"]
        bc = self.cfg["boundary_conditions"]
        mat = self.cfg["material_sic"]

        steps = int(sol["steps"])
        if power_off_after_step is not None and not 1 <= power_off_after_step < steps:
            raise ValueError("Power-off step must leave at least one heating and cooling step.")
        dt = float(sol["end_time_nd"]) / steps
        picard = int(sol["picard_iters"])
        use_ckpt = bool(sol.get("use_checkpoint", False))
        biot_val = float(biot if biot is not None else bc["biot_heatsink"])
        s_mode = side_mode if side_mode is not None else str(bc["mechanical_side_mode"])
        s_clamp = float(side_clamp_strain if side_clamp_strain is not None else bc["side_clamp_strain"])
        t_tract = float(top_traction_MPa if top_traction_MPa is not None else bc["top_traction_MPa"]) / (
            float(self.cfg["device"]["sigma0_MPa"])
        )

        if coupling_fn is None:
            gamma_T = float(mat["gamma_T"])
            coupling_fn = lambda th, sh, em: default_baseline_mobility(th, sh, em, gamma_T=gamma_T)
        if k_fn is None:
            k_fn = lambda th: torch.ones_like(th)

        vds_nd = torch.as_tensor(vds_V, dtype=self.dtype) / self.scales.V0_V
        theta_amb = (float(tamb_K) - self.scales.T0_K) / self.scales.T0_K

        if sensor_coords is None:
            sensor_coords = [
                (self.ny - 1, self.nx // 4),
                (self.ny - 1, self.nx // 2),
                (self.ny // 2, self.nx // 2),
                (1, self.nx // 2),
            ]

        theta = torch.full((self.ny, self.nx), theta_amb, dtype=self.dtype)
        sigma_h = torch.zeros_like(theta)
        e_mag = torch.zeros_like(theta)

        def one_step(th_prev: torch.Tensor, sh_prev: torch.Tensor, em_prev: torch.Tensor, bias: torch.Tensor):
            th_cur = th_prev
            sh_cur = sh_prev
            em_cur = em_prev
            phi_cur = torch.zeros_like(th_prev)
            ex_cur = torch.zeros_like(th_prev)
            ey_cur = torch.zeros_like(th_prev)
            jx_cur = torch.zeros_like(th_prev)
            jy_cur = torch.zeros_like(th_prev)
            q_cur = torch.zeros_like(th_prev)
            k_cur = torch.ones_like(th_prev)
            mu_cur = torch.ones_like(th_prev)
            mech_cur: dict[str, torch.Tensor] = {}
            picard_res = torch.tensor(0.0, dtype=self.dtype)

            for _ in range(picard):
                th_old = th_cur
                sig_eff, mu_cur = self._effective_conductivity(th_cur, sh_cur, em_cur, vgs_V, coupling_fn)
                phi_cur = self.solve_electrical(sig_eff, bias)
                dphi_dx, dphi_dy = _grad_2d(phi_cur, self.hx, self.hy)
                ex_cur = -dphi_dx
                ey_cur = -dphi_dy
                jx_cur = sig_eff * ex_cur
                jy_cur = sig_eff * ey_cur
                em_cur = torch.sqrt(dphi_dx * dphi_dx + dphi_dy * dphi_dy + 1e-16)
                q_cur = self.scales.joule_scale * sig_eff * (dphi_dx * dphi_dx + dphi_dy * dphi_dy)
                k0_ratio = max(0.05, min(20.0, float(mat.get("k0_W_mK", 370.0)) / 370.0))
                k_cur = torch.clamp(k_fn(th_cur), min=0.1) * k0_ratio
                th_cur = self.step_thermal(th_prev, k_cur, q_cur, dt, theta_amb, biot_val)
                mech_cur = self.solve_mechanical_full(
                    th_cur, side_mode=s_mode, side_clamp_strain=s_clamp, top_traction=t_tract
                )
                sh_cur = mech_cur["sigma_h"]
                picard_res = torch.sqrt(torch.mean((th_cur - th_old) ** 2))

            return (
                phi_cur, ex_cur, ey_cur, em_cur, jx_cur, jy_cur, th_cur, q_cur, k_cur,
                mech_cur["ux"], mech_cur["uy"], mech_cur["sxx"], mech_cur["syy"],
                mech_cur["sxy"], mech_cur["szz"], sh_cur, mu_cur, picard_res,
            )

        lists: dict[str, list[torch.Tensor]] = {
            k: [] for k in (
                "phi", "ex", "ey", "emag", "jx", "jy", "rho", "theta", "qj", "keff",
                "ux", "uy", "sxx", "syy", "sxy", "szz", "sig", "mu", "id", "sens", "disp",
            )
        }
        last_picard = 0.0
        for step in range(steps):
            bias = vds_nd if power_off_after_step is None or step < power_off_after_step else torch.zeros_like(vds_nd)
            if use_ckpt and torch.is_grad_enabled():
                res = torch.utils.checkpoint.checkpoint(one_step, theta, sigma_h, e_mag, bias, use_reentrant=False)
            else:
                res = one_step(theta, sigma_h, e_mag, bias)

            (
                phi, ex, ey, e_mag, jx, jy, theta, q_j, k_f,
                ux, uy, sxx, syy, sxy, szz, sigma_h, mu_eff, p_res,
            ) = res
            last_picard = float(p_res.detach().item())
            rho_nd = self.compute_space_charge(phi)

            sig_eff, _ = self._effective_conductivity(theta, sigma_h, e_mag, vgs_V, coupling_fn)
            _, dphi_dy = _grad_2d(phi, self.hx, self.hy)
            jy_bottom = sig_eff[0, :] * (-dphi_dy[0, :])
            id_nd = torch.trapezoid(jy_bottom, dx=self.hx)
            sens_t = torch.stack([theta[j, i] for (j, i) in sensor_coords])

            for key, val in [
                ("phi", phi), ("ex", ex), ("ey", ey), ("emag", e_mag), ("jx", jx), ("jy", jy),
                ("rho", rho_nd), ("theta", theta), ("qj", q_j), ("keff", k_f),
                ("ux", ux), ("uy", uy), ("sxx", sxx), ("syy", syy), ("sxy", sxy), ("szz", szz),
                ("sig", sigma_h), ("mu", mu_eff), ("id", id_nd), ("sens", sens_t), ("disp", uy[-1, :]),
            ]:
                lists[key].append(val)

        # Final-step physical diagnostics (no extra grad overhead)
        with torch.no_grad():
            dth_dy_bot = (-3.0 * theta[0, :] + 4.0 * theta[1, :] - theta[2, :]) / (2.0 * self.hy)
            robin_res = float(torch.sqrt(torch.mean((-k_f[0, :] * dth_dy_bot - biot_val * (theta[0, :] - theta_amb)) ** 2)).item())
            djx_dx, _ = _grad_2d(jx, self.hx, self.hy)
            _, djy_dy = _grad_2d(jy, self.hx, self.hy)
            cont_res = float(torch.sqrt(torch.mean((djx_dx[2:-2, 2:-2] + djy_dy[2:-2, 2:-2]) ** 2)).item())
            dsxx_dx, _ = _grad_2d(sxx, self.hx, self.hy)
            _, dsxy_dy = _grad_2d(sxy, self.hx, self.hy)
            dsxy_dx, _ = _grad_2d(sxy, self.hx, self.hy)
            _, dsyy_dy = _grad_2d(syy, self.hx, self.hy)
            force_res = float(torch.sqrt(torch.mean((dsxx_dx[2:-2, 2:-2] + dsxy_dy[2:-2, 2:-2]) ** 2 + (dsxy_dx[2:-2, 2:-2] + dsyy_dy[2:-2, 2:-2]) ** 2)).item())

            # Electrical energy consistency: int(J.E dA) vs V_ds * I_d
            j_dot_e = jx * ex + jy * ey
            p_bulk = float(torch.trapezoid(torch.trapezoid(j_dot_e, dx=self.hx, dim=1), dx=self.hy, dim=0).item())
            p_term = float((bias * lists["id"][-1]).item())
            elec_power_mismatch = abs(p_bulk - p_term) / (abs(p_term) + 1e-8)

        return SimulationOutput(
            current_id=torch.stack(lists["id"]),
            temp_sensors=torch.stack(lists["sens"]),
            surface_disp_y=torch.stack(lists["disp"]),
            phi=torch.stack(lists["phi"]),
            ex=torch.stack(lists["ex"]),
            ey=torch.stack(lists["ey"]),
            e_mag=torch.stack(lists["emag"]),
            jx=torch.stack(lists["jx"]),
            jy=torch.stack(lists["jy"]),
            space_charge_nd=torch.stack(lists["rho"]),
            theta=torch.stack(lists["theta"]),
            q_joule=torch.stack(lists["qj"]),
            k_eff=torch.stack(lists["keff"]),
            ux=torch.stack(lists["ux"]),
            uy=torch.stack(lists["uy"]),
            sxx=torch.stack(lists["sxx"]),
            syy=torch.stack(lists["syy"]),
            sxy=torch.stack(lists["sxy"]),
            szz=torch.stack(lists["szz"]),
            sigma_h=torch.stack(lists["sig"]),
            mu_eff=torch.stack(lists["mu"]),
            boundary_residuals={
                "thermal_robin": robin_res,
                "electrical_power_mismatch": elec_power_mismatch,
            },
            diagnostics={
                "continuity_residual": cont_res,
                "energy_balance_residual": robin_res,
                "force_equilibrium_residual": force_res,
                "picard_residual": last_picard,
                "converged": bool(last_picard < 0.05 and torch.isfinite(lists["id"][-1]).item()),
            },
        )
