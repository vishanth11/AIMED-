"""Phase 5B (Work Package C): 4H-SiC Anisotropic Elasticity, Coordinate Registration, Inverse Stress Reconstruction & UQ."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any
import numpy as np
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve


# Kamitani et al. (1997), J. Appl. Phys. 82, 3152-3154, DOI: 10.1063/1.366100
FOUR_H_SIC_STIFFNESS_GPA: dict[str, dict[str, float]] = {
    "C11": {"value": 501.0, "sd": 4.0},
    "C12": {"value": 111.0, "sd": 5.0},
    "C13": {"value": 52.0, "sd": 9.0},
    "C33": {"value": 553.0, "sd": 4.0},
    "C44": {"value": 163.0, "sd": 4.0},
}

ISOTROPIC_SIC_APPROX: dict[str, float] = {
    "E_GPa": 410.0,
    "nu": 0.14,
    "alpha_1_K": 4.2e-6,
}


def build_4h_sic_constitutive_2d(
    orientation: str = "c_axis_vertical",
    mode: str = "plane_strain",
    offcut_deg: float | None = None,
    stiffness_gpa: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Return 2D constitutive matrix D (GPa) in Voigt order [xx, yy, xy] and out-of-plane zz coupling vector.

    Coordinate convention:
    - x: lateral device width ([11-20] for c_axis_vertical)
    - y: vertical drift axis ([0001] for c_axis_vertical)
    - z: out-of-plane depth ([1-100])
    """
    if orientation == "isotropic_approx":
        E = float((stiffness_gpa or {}).get("E_GPa", ISOTROPIC_SIC_APPROX["E_GPa"]))
        nu = float((stiffness_gpa or {}).get("nu", ISOTROPIC_SIC_APPROX["nu"]))
        c11_val = E * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
        c12_val = E * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
        c44_val = E / (2.0 * (1.0 + nu))
        C3d = np.array(
            [
                [c11_val, c12_val, c12_val, 0.0],
                [c12_val, c11_val, c12_val, 0.0],
                [c12_val, c12_val, c11_val, 0.0],
                [0.0, 0.0, 0.0, c44_val],
            ],
            dtype=float,
        )
        angle_deg = 0.0
    else:
        st = stiffness_gpa or {k: v["value"] for k, v in FOUR_H_SIC_STIFFNESS_GPA.items()}
        c11 = float(st["C11"])
        c12 = float(st["C12"])
        c13 = float(st["C13"])
        c33 = float(st["C33"])
        c44 = float(st["C44"])
        # Voigt ordering in (x, y, z, xy) where y is crystal [0001] c-axis
        C0 = np.array(
            [
                [c11, c13, c12, 0.0],
                [c13, c33, c13, 0.0],
                [c12, c13, c11, 0.0],
                [0.0, 0.0, 0.0, c44],
            ],
            dtype=float,
        )
        if offcut_deg is not None:
            angle_deg = float(offcut_deg)
        elif orientation == "c_axis_4deg_offcut":
            angle_deg = 4.0
        elif orientation == "c_axis_vertical":
            angle_deg = 0.0
        else:
            raise ValueError(f"Unsupported crystal orientation: {orientation!r}")

        if abs(angle_deg) > 1e-9:
            th = math.radians(angle_deg)
            c, s = math.cos(th), math.sin(th)
            # In-plane engineering Voigt strain/stress transformation [xx, yy, zz, xy]
            M = np.array(
                [
                    [c * c, s * s, 0.0, 2.0 * c * s],
                    [s * s, c * c, 0.0, -2.0 * c * s],
                    [0.0, 0.0, 1.0, 0.0],
                    [-c * s, c * s, 0.0, c * c - s * s],
                ],
                dtype=float,
            )
            C3d = M @ C0 @ M.T
        else:
            C3d = C0

    # Reduce 4x4 [xx, yy, zz, xy] -> 3x3 [xx, yy, xy] + zz row [c_zx, c_zy, c_zxy]
    idx_ip = [0, 1, 3]
    C_ip = C3d[np.ix_(idx_ip, idx_ip)]
    C_iz = C3d[idx_ip, 2]
    C_zz = float(C3d[2, 2])

    if mode == "plane_strain":
        D2d = C_ip.copy()
        zz_vec = C_iz.copy()
        zz_thermal_factor = C_zz + float(np.sum(C_iz[:2]))
    elif mode == "plane_stress":
        # Static condensation for sigma_zz = 0 -> eps_zz = -(C_iz^T eps_ip - (C_iz_sum + C_zz)*eps_th) / C_zz
        D2d = C_ip - np.outer(C_iz, C_iz) / max(C_zz, 1e-9)
        zz_vec = np.zeros(3, dtype=float)
        zz_thermal_factor = 0.0
    else:
        raise ValueError(f"Unsupported stress approximation mode: {mode!r}")

    return {
        "orientation": orientation,
        "offcut_deg": angle_deg,
        "mode": mode,
        "D_2d_GPa": D2d,
        "C_3d_GPa": C3d,
        "zz_coupling_GPa": zz_vec,
        "zz_thermal_factor_GPa": float(zz_thermal_factor),
        "provenance": "Kamitani et al. 1997 (DOI: 10.1063/1.366100)" if orientation != "isotropic_approx" else "Isotropic SiC reference",
    }


@dataclass
class CoordinateRegistration:
    """Invertible 2D affine registration linking fixture_mm, dic_px, device_um, and solver_nd."""

    device_lx_um: float = 20.0
    device_ly_um: float = 20.0
    dic_origin_px: tuple[float, float] = (0.0, 0.0)
    dic_scale_um_per_px: float = 0.20
    dic_rotation_deg: float = 0.0
    fixture_offset_mm: tuple[float, float] = (0.0, 0.0)

    def dic_to_device_um(self, px_x: float, px_y: float) -> tuple[float, float]:
        dx = (px_x - self.dic_origin_px[0]) * self.dic_scale_um_per_px
        dy = (px_y - self.dic_origin_px[1]) * self.dic_scale_um_per_px
        th = math.radians(self.dic_rotation_deg)
        x_um = dx * math.cos(th) - dy * math.sin(th)
        y_um = dx * math.sin(th) + dy * math.cos(th)
        return float(x_um), float(y_um)

    def device_um_to_dic(self, x_um: float, y_um: float) -> tuple[float, float]:
        th = math.radians(-self.dic_rotation_deg)
        dx = x_um * math.cos(th) - y_um * math.sin(th)
        dy = x_um * math.sin(th) + y_um * math.cos(th)
        px_x = dx / self.dic_scale_um_per_px + self.dic_origin_px[0]
        px_y = dy / self.dic_scale_um_per_px + self.dic_origin_px[1]
        return float(px_x), float(px_y)

    def device_um_to_solver_nd(self, x_um: float, y_um: float) -> tuple[float, float]:
        return float(x_um / self.device_ly_um), float(y_um / self.device_ly_um)

    def fixture_mm_to_device_um(self, x_mm: float, y_mm: float) -> tuple[float, float]:
        return float((x_mm - self.fixture_offset_mm[0]) * 1e3), float((y_mm - self.fixture_offset_mm[1]) * 1e3)

    def to_metadata(self) -> dict[str, Any]:
        return {
            "device_domain_um": [self.device_lx_um, self.device_ly_um],
            "dic_origin_px": list(self.dic_origin_px),
            "dic_scale_um_per_px": self.dic_scale_um_per_px,
            "dic_rotation_deg": self.dic_rotation_deg,
            "fixture_offset_mm": list(self.fixture_offset_mm),
            "invertible": True,
        }


def _solve_anisotropic_2d(
    nx: int,
    ny: int,
    lx_um: float,
    ly_um: float,
    D_2d_GPa: np.ndarray,
    zz_coupling_GPa: np.ndarray,
    delta_T_K: np.ndarray,
    alpha_1_K: float,
    top_traction_MPa: float,
    side_mode: str = "free",
    bending_moment_MPa: float = 0.0,
) -> dict[str, Any]:
    """Forward 2D anisotropic elasticity solve on finite-difference grid; returns displacement, strain, stress in MPa."""
    hx = lx_um / max(1, nx - 1)
    hy = ly_um / max(1, ny - 1)
    D_MPa = D_2d_GPa * 1e3
    d11 = float(D_MPa[0, 0])
    d12 = float(D_MPa[0, 1])
    d22 = float(D_MPa[1, 1])
    d66 = float(D_MPa[2, 2])
    # Thermal stress coefficients: beta_x, beta_y (MPa) * eps_th
    beta_x = float(d11 + d12 + zz_coupling_GPa[0] * 1e3) * alpha_1_K
    beta_y = float(d12 + d22 + zz_coupling_GPa[1] * 1e3) * alpha_1_K
    # Convert delta_T_K gradient in (x, y)
    dT_dy, dT_dx = np.gradient(delta_T_K, hy, hx)

    n_tot = 2 * ny * nx
    A = lil_matrix((n_tot, n_tot), dtype=float)
    b = np.zeros(n_tot, dtype=float)
    hx2, hy2, hxy4 = hx * hx, hy * hy, 4.0 * hx * hy

    def idx(j: int, i: int, comp: int) -> int:
        return 2 * (j * nx + i) + comp

    # Effective top + lateral traction field (top_traction_MPa positive compressive/tensile + 4PB linear top moment)
    x_norm = np.linspace(-1.0, 1.0, nx)
    for j in range(ny):
        for i in range(nx):
            rx, ry = idx(j, i, 0), idx(j, i, 1)
            if j == 0:
                A[rx, rx] = 1.0
                A[ry, ry] = 1.0
                continue
            if j == ny - 1:
                # Top boundary normal traction = top_traction_MPa + beta_y * dT
                # Zero shear traction on top
                A[rx, idx(j, i, 0)] += 3.0 * d66 / (2.0 * hy)
                A[rx, idx(j - 1, i, 0)] += -4.0 * d66 / (2.0 * hy)
                A[rx, idx(j - 2, i, 0)] += 1.0 * d66 / (2.0 * hy)
                il, ir = max(0, i - 1), min(nx - 1, i + 1)
                A[rx, idx(j, ir, 1)] += d66 / ((ir - il) * hx)
                A[rx, idx(j, il, 1)] += -d66 / ((ir - il) * hx)

                A[ry, idx(j, i, 1)] += 3.0 * d22 / (2.0 * hy)
                A[ry, idx(j - 1, i, 1)] += -4.0 * d22 / (2.0 * hy)
                A[ry, idx(j - 2, i, 1)] += 1.0 * d22 / (2.0 * hy)
                A[ry, idx(j, ir, 0)] += d12 / ((ir - il) * hx)
                A[ry, idx(j, il, 0)] += -d12 / ((ir - il) * hx)
                b[ry] = top_traction_MPa + beta_y * delta_T_K[j, i]
                continue
            if i == 0 or i == nx - 1:
                if side_mode == "clamped":
                    A[rx, rx] = 1.0
                    A[ry, ry] = 1.0
                else:
                    # Four-point bending induces linear longitudinal sigma_xx(y) across die thickness!
                    y_centered = 2.0 * (j / max(1, ny - 1)) - 1.0
                    sig_bend = bending_moment_MPa * y_centered
                    sgn = -1.0 if i == 0 else 1.0
                    i1 = 1 if i == 0 else nx - 2
                    i2 = 2 if i == 0 else nx - 3
                    A[rx, idx(j, i, 0)] += sgn * 3.0 * d11 / (2.0 * hx)
                    A[rx, idx(j, i1, 0)] += -sgn * 4.0 * d11 / (2.0 * hx)
                    A[rx, idx(j, i2, 0)] += sgn * 1.0 * d11 / (2.0 * hx)
                    A[rx, idx(j + 1, i, 1)] += d12 / (2.0 * hy)
                    A[rx, idx(j - 1, i, 1)] += -d12 / (2.0 * hy)
                    b[rx] = sig_bend + beta_x * delta_T_K[j, i]

                    A[ry, idx(j, i, 1)] += sgn * 3.0 * d66 / (2.0 * hx)
                    A[ry, idx(j, i1, 1)] += -sgn * 4.0 * d66 / (2.0 * hx)
                    A[ry, idx(j, i2, 1)] += sgn * 1.0 * d66 / (2.0 * hx)
                    A[ry, idx(j + 1, i, 0)] += d66 / (2.0 * hy)
                    A[ry, idx(j - 1, i, 0)] += -d66 / (2.0 * hy)
                continue

            A[rx, idx(j, i, 0)] = -2.0 * d11 / hx2 - 2.0 * d66 / hy2
            A[rx, idx(j, i + 1, 0)] = d11 / hx2
            A[rx, idx(j, i - 1, 0)] = d11 / hx2
            A[rx, idx(j + 1, i, 0)] = d66 / hy2
            A[rx, idx(j - 1, i, 0)] = d66 / hy2
            A[rx, idx(j + 1, i + 1, 1)] = (d12 + d66) / hxy4
            A[rx, idx(j + 1, i - 1, 1)] = -(d12 + d66) / hxy4
            A[rx, idx(j - 1, i + 1, 1)] = -(d12 + d66) / hxy4
            A[rx, idx(j - 1, i - 1, 1)] = (d12 + d66) / hxy4
            b[rx] = beta_x * dT_dx[j, i]

            A[ry, idx(j, i, 1)] = -2.0 * d66 / hx2 - 2.0 * d22 / hy2
            A[ry, idx(j, i + 1, 1)] = d66 / hx2
            A[ry, idx(j, i - 1, 1)] = d66 / hx2
            A[ry, idx(j + 1, i, 1)] = d22 / hy2
            A[ry, idx(j - 1, i, 1)] = d22 / hy2
            A[ry, idx(j + 1, i + 1, 0)] = (d12 + d66) / hxy4
            A[ry, idx(j + 1, i - 1, 0)] = -(d12 + d66) / hxy4
            A[ry, idx(j - 1, i + 1, 0)] = -(d12 + d66) / hxy4
            A[ry, idx(j - 1, i - 1, 0)] = (d12 + d66) / hxy4
            b[ry] = beta_y * dT_dy[j, i]

    u_flat = spsolve(A.tocsr(), b)
    ux = u_flat[0::2].reshape(ny, nx)
    uy = u_flat[1::2].reshape(ny, nx)
    dux_dy, dux_dx = np.gradient(ux, hy, hx)
    duy_dy, duy_dx = np.gradient(uy, hy, hx)
    exx, eyy, exy = dux_dx, duy_dy, 0.5 * (dux_dy + duy_dx)

    sxx = d11 * exx + d12 * eyy - beta_x * delta_T_K
    syy = d12 * exx + d22 * eyy - beta_y * delta_T_K
    sxy = 2.0 * d66 * exy
    czx = float(zz_coupling_GPa[0]) * 1e3
    czy = float(zz_coupling_GPa[1]) * 1e3
    beta_z = (czx + czy) * alpha_1_K
    szz = czx * exx + czy * eyy - beta_z * delta_T_K if (abs(czx) + abs(czy)) > 0 else np.zeros_like(sxx)
    sigma_h = (sxx + syy + szz) / 3.0

    # Body equilibrium residual ||div(sigma)|| inside interior
    dsxx_dx = np.gradient(sxx, hx, axis=1)
    dsxy_dy = np.gradient(sxy, hy, axis=0)
    dsxy_dx = np.gradient(sxy, hx, axis=1)
    dsyy_dy = np.gradient(syy, hy, axis=0)
    eq_res = float(np.sqrt(np.mean((dsxx_dx[1:-1, 1:-1] + dsxy_dy[1:-1, 1:-1]) ** 2 + (dsxy_dx[1:-1, 1:-1] + dsyy_dy[1:-1, 1:-1]) ** 2)))

    return {
        "ux_um": ux,
        "uy_um": uy,
        "exx": exx,
        "eyy": eyy,
        "exy": exy,
        "sxx_MPa": sxx,
        "syy_MPa": syy,
        "szz_MPa": szz,
        "sxy_MPa": sxy,
        "sigma_h_MPa": sigma_h,
        "equilibrium_residual_MPa_per_um": eq_res,
    }


def reconstruct_stress_field(
    nx: int = 9,
    ny: int = 9,
    lx_um: float = 20.0,
    ly_um: float = 20.0,
    delta_T_K: np.ndarray | float = 0.0,
    applied_top_traction_MPa: float = 0.0,
    applied_bending_MPa: float = 0.0,
    observed_surface_strain_xx: float | None = None,
    observed_surface_disp_y_um: float | None = None,
    side_mode: str = "free",
    orientation: str = "c_axis_4deg_offcut",
    mode: str = "plane_strain",
    n_mc: int = 25,
    strain_noise: float = 3e-5,
    temp_noise_K: float = 0.8,
    seed: int = 42,
) -> dict[str, Any]:
    """Inverse thermo-mechanical reconstruction fusing physics equilibrium + surface strain/disp observations + MC UQ."""
    dT = np.full((ny, nx), float(delta_T_K), dtype=float) if np.isscalar(delta_T_K) else np.asarray(delta_T_K, dtype=float)
    constit = build_4h_sic_constitutive_2d(orientation=orientation, mode=mode)
    alpha_1 = ISOTROPIC_SIC_APPROX["alpha_1_K"]

    # If surface strain observation H_eps(eps_sim) is supplied, invert effective bending moment cleanly
    eff_bend = float(applied_bending_MPa)
    eff_top = float(applied_top_traction_MPa)
    obs_residual = 0.0

    if observed_surface_strain_xx is not None or observed_surface_disp_y_um is not None:
        for _gn in range(3):
            base_f = _solve_anisotropic_2d(nx, ny, lx_um, ly_um, constit["D_2d_GPa"], constit["zz_coupling_GPa"], dT, alpha_1, eff_top, side_mode, eff_bend)
            if observed_surface_strain_xx is not None:
                p1 = _solve_anisotropic_2d(nx, ny, lx_um, ly_um, constit["D_2d_GPa"], constit["zz_coupling_GPa"], dT, alpha_1, eff_top, side_mode, eff_bend + 10.0)
                s_cur = float(np.mean(base_f["exx"][-1, 1:-1]))
                d_s = float(np.mean(p1["exx"][-1, 1:-1]) - s_cur) / 10.0
                if abs(d_s) > 1e-12:
                    eff_bend = eff_bend + (float(observed_surface_strain_xx) - s_cur) / d_s
            if observed_surface_disp_y_um is not None:
                p2 = _solve_anisotropic_2d(nx, ny, lx_um, ly_um, constit["D_2d_GPa"], constit["zz_coupling_GPa"], dT, alpha_1, eff_top + 10.0, side_mode, eff_bend)
                u_cur = float(np.mean(base_f["uy_um"][-1, :]))
                d_u = float(np.mean(p2["uy_um"][-1, :]) - u_cur) / 10.0
                if abs(d_u) > 1e-12:
                    eff_top = eff_top + (float(observed_surface_disp_y_um) - u_cur) / d_u

    rec = _solve_anisotropic_2d(nx, ny, lx_um, ly_um, constit["D_2d_GPa"], constit["zz_coupling_GPa"], dT, alpha_1, eff_top, side_mode, eff_bend)
    # Plane-stress vs plane-strain comparison for sigma_zz sensitivity verification
    alt_mode = "plane_stress" if mode == "plane_strain" else "plane_strain"
    alt_c = build_4h_sic_constitutive_2d(orientation=orientation, mode=alt_mode)
    alt_rec = _solve_anisotropic_2d(nx, ny, lx_um, ly_um, alt_c["D_2d_GPa"], alt_c["zz_coupling_GPa"], dT, alpha_1, eff_top, side_mode, eff_bend)
    mode_delta_MPa = float(np.sqrt(np.mean((rec["sigma_h_MPa"] - alt_rec["sigma_h_MPa"]) ** 2)))

    if observed_surface_strain_xx is not None:
        obs_residual = float(abs(float(np.mean(rec["exx"][-1, 1:-1])) - float(observed_surface_strain_xx)))

    # Monte Carlo uncertainty propagation across Cij constants, strain noise, load/geom jitter, and T uncertainty
    rng = np.random.default_rng(seed)
    mc_sh = []
    mc_chan_sh = []
    ch_j = max(1, int(0.8 * ny))
    ch_i = max(2, int(0.45 * nx))
    for _ in range(n_mc):
        st_mc = {
            k: float(rng.normal(v["value"], v["sd"]))
            for k, v in FOUR_H_SIC_STIFFNESS_GPA.items()
        }
        c_mc = build_4h_sic_constitutive_2d(
            orientation="c_axis_4deg_offcut" if orientation != "isotropic_approx" else "isotropic_approx",
            mode=mode,
            offcut_deg=constit["offcut_deg"] + float(rng.normal(0.0, 0.5)) if orientation != "isotropic_approx" else None,
            stiffness_gpa=st_mc if orientation != "isotropic_approx" else {"E_GPa": float(rng.normal(410.0, 8.0)), "nu": 0.14},
        )
        dT_mc = dT + float(rng.normal(0.0, temp_noise_K))
        top_mc = eff_top * float(rng.normal(1.0, 0.03))
        bend_mc = eff_bend * float(rng.normal(1.0, 0.03)) + float(rng.normal(0.0, strain_noise * 4.5e5))
        lx_mc = lx_um * float(rng.normal(1.0, 0.015))
        ly_mc = ly_um * float(rng.normal(1.0, 0.015))
        sol_mc = _solve_anisotropic_2d(nx, ny, lx_mc, ly_mc, c_mc["D_2d_GPa"], c_mc["zz_coupling_GPa"], dT_mc, alpha_1, top_mc, side_mode, bend_mc)
        mc_sh.append(sol_mc["sigma_h_MPa"])
        mc_chan_sh.append(float(np.mean(sol_mc["sigma_h_MPa"][ch_j:, :ch_i])))

    sh_stack = np.stack(mc_sh, axis=0)
    sh_std_field = np.std(sh_stack, axis=0, ddof=1)
    ch_mean = float(np.mean(rec["sigma_h_MPa"][ch_j:, :ch_i]))
    ch_std = float(np.std(mc_chan_sh, ddof=1))

    return {
        "orientation": orientation,
        "offcut_deg": constit["offcut_deg"],
        "mode": mode,
        "provenance": constit["provenance"],
        "inferred_top_traction_MPa": float(eff_top),
        "inferred_bending_MPa": float(eff_bend),
        "channel_hydrostatic_stress_MPa": ch_mean,
        "channel_sigma_h_std_MPa": ch_std,
        "channel_sigma_h_ci90_MPa": [float(np.quantile(mc_chan_sh, 0.05)), float(np.quantile(mc_chan_sh, 0.95))],
        "top_surface_sigma_h_mean_MPa": float(np.mean(rec["sigma_h_MPa"][-1, :])),
        "plane_strain_vs_plane_stress_rmse_MPa": mode_delta_MPa,
        "equilibrium_residual_MPa_per_um": rec["equilibrium_residual_MPa_per_um"],
        "surface_strain_assimilation_residual": obs_residual,
        "x_coords_um": np.linspace(0.0, lx_um, nx).tolist(),
        "y_coords_um": np.linspace(0.0, ly_um, ny).tolist(),
        "fields": {
            "ux_um": rec["ux_um"].tolist(),
            "uy_um": rec["uy_um"].tolist(),
            "exx": rec["exx"].tolist(),
            "sigma_h_MPa": rec["sigma_h_MPa"].tolist(),
            "sigma_h_std_MPa": sh_std_field.tolist(),
            "sxx_MPa": rec["sxx_MPa"].tolist(),
            "syy_MPa": rec["syy_MPa"].tolist(),
            "szz_MPa": rec["szz_MPa"].tolist(),
        },
        "distinction_note": (
            "Measured inputs are surface displacement/strain only; internal 2D stress tensors and hydrostatic stress "
            "sigma_h = (sxx+syy+szz)/3 are model-reconstructed quantities with Monte Carlo material/geometry uncertainty."
        ),
    }
