"""Verification tests for AIMED Module 1.1: Differentiable 2D SiC MOSFET Simulator."""

from __future__ import annotations

import copy
import math
import unittest
import torch

from aimed.config import load_config
from aimed.simulator import SiCMOSFETSimulator, default_baseline_mobility


class TestAIMEDSimulator(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_config()
        torch.manual_seed(self.cfg["seed"])

    def test_mms_electrical_second_order(self) -> None:
        errors = []
        for n in (9, 17, 33):
            sim = SiCMOSFETSimulator(self.cfg, nx=n, ny=n)
            x, y = sim.xx, sim.yy
            phi_ex = torch.sin(math.pi * x) * torch.sin(math.pi * y) + 0.3 * x * y
            sig = 1.0 + 0.4 * x + 0.2 * y
            # -div(sig * grad phi_ex)
            dphidx = math.pi * torch.cos(math.pi * x) * torch.sin(math.pi * y) + 0.3 * y
            dphidy = math.pi * torch.sin(math.pi * x) * torch.cos(math.pi * y) + 0.3 * x
            d2x = -(math.pi ** 2) * torch.sin(math.pi * x) * torch.sin(math.pi * y)
            d2y = -(math.pi ** 2) * torch.sin(math.pi * x) * torch.sin(math.pi * y)
            rhs = -(0.4 * dphidx + 0.2 * dphidy + sig * (d2x + d2y))

            phi_num = sim.solve_electrical(sig, vds_nd=0.0, rhs=rhs, dirichlet_all=phi_ex)
            err = torch.sqrt(torch.mean((phi_num - phi_ex) ** 2)).item()
            errors.append(err)

        order1 = math.log2(errors[0] / errors[1])
        order2 = math.log2(errors[1] / errors[2])
        self.assertGreater(order1, 1.85)
        self.assertGreater(order2, 1.90)

    def test_mms_thermal_second_order(self) -> None:
        errors = []
        dt = 0.05
        biot = 0.8
        theta_amb = 0.1
        for n in (9, 17, 33):
            sim = SiCMOSFETSimulator(self.cfg, nx=n, ny=n)
            x, y = sim.xx, sim.yy
            th_ex = torch.sin(math.pi * x) * torch.sin(math.pi * y) + 0.15 * (1.0 - y)
            k = 1.0 + 0.25 * x
            dthdx = math.pi * torch.cos(math.pi * x) * torch.sin(math.pi * y)
            d2x = -(math.pi ** 2) * torch.sin(math.pi * x) * torch.sin(math.pi * y)
            d2y = -(math.pi ** 2) * torch.sin(math.pi * x) * torch.sin(math.pi * y)
            lap = 0.25 * dthdx + k * (d2x + d2y)
            th_prev = th_ex.clone()
            rhs_extra = -lap
            th_num = sim.step_thermal(
                th_prev, k, torch.zeros_like(th_ex), dt, theta_amb, biot,
                rhs_extra=rhs_extra, dirichlet_all=th_ex,
            )
            err = torch.sqrt(torch.mean((th_num - th_ex) ** 2)).item()
            errors.append(err)

        order1 = math.log2(errors[0] / errors[1])
        order2 = math.log2(errors[1] / errors[2])
        self.assertGreater(order1, 1.85)
        self.assertGreater(order2, 1.90)

    def test_mms_mechanical_second_order(self) -> None:
        errors = []
        for n in (9, 17, 33):
            sim = SiCMOSFETSimulator(self.cfg, nx=n, ny=n)
            x, y = sim.xx, sim.yy
            lam = sim.scales.lambda_nd
            mu = sim.scales.shear_nd
            c11 = lam + 2.0 * mu
            beta_th = (3.0 * lam + 2.0 * mu) * sim.scales.alpha_th_nd

            ux_ex = 0.02 * torch.sin(math.pi * x) * torch.sin(math.pi * y)
            uy_ex = 0.015 * torch.sin(math.pi * x) * torch.sin(2.0 * math.pi * y)
            th_ex = 0.2 * x * y

            ux_xx = -0.02 * (math.pi ** 2) * torch.sin(math.pi * x) * torch.sin(math.pi * y)
            ux_yy = -0.02 * (math.pi ** 2) * torch.sin(math.pi * x) * torch.sin(math.pi * y)
            ux_xy = 0.02 * (math.pi ** 2) * torch.cos(math.pi * x) * torch.cos(math.pi * y)

            uy_xx = -0.015 * (math.pi ** 2) * torch.sin(math.pi * x) * torch.sin(2.0 * math.pi * y)
            uy_yy = -0.015 * ((2.0 * math.pi) ** 2) * torch.sin(math.pi * x) * torch.sin(2.0 * math.pi * y)
            uy_xy = 0.015 * 2.0 * (math.pi ** 2) * torch.cos(math.pi * x) * torch.cos(2.0 * math.pi * y)

            dth_dx = 0.2 * y
            dth_dy = 0.2 * x
            fx = -(c11 * ux_xx + mu * ux_yy + (lam + mu) * uy_xy - beta_th * dth_dx)
            fy = -(mu * uy_xx + c11 * uy_yy + (lam + mu) * ux_xy - beta_th * dth_dy)

            ux_num, uy_num, _ = sim.solve_mechanical(
                th_ex, rhs_fx=fx, rhs_fy=fy, dirichlet_ux=ux_ex, dirichlet_uy=uy_ex
            )
            err = torch.sqrt(torch.mean((ux_num - ux_ex) ** 2 + (uy_num - uy_ex) ** 2)).item()
            errors.append(err)

        order1 = math.log2(errors[0] / errors[1])
        order2 = math.log2(errors[1] / errors[2])
        self.assertGreater(order1, 1.85)
        self.assertGreater(order2, 1.90)

    def test_coupled_mesh_convergence(self) -> None:
        ids, tmaxs = [], []
        for n in (9, 17, 33):
            cfg_n = copy.deepcopy(self.cfg)
            cfg_n["device"]["channel_width_frac"] = 0.5
            cfg_n["device"]["channel_depth_frac"] = 0.25
            cfg_n["solver"]["steps"] = 3
            sim = SiCMOSFETSimulator(cfg_n, nx=n, ny=n)
            out = sim.simulate(vds_V=8.0, vgs_V=12.0, tamb_K=300.0)
            ids.append(out.current_id[-1].item())
            tmaxs.append(out.theta[-1].max().item())

        diff_12 = abs(ids[1] - ids[0])
        diff_23 = abs(ids[2] - ids[1])
        self.assertLess(diff_23, diff_12)
        self.assertLess(abs(tmaxs[2] - tmaxs[1]), abs(tmaxs[1] - tmaxs[0]))

    def test_baseline_mobility_and_self_heating_ndc(self) -> None:
        # 1. Mobility decreases monotonically with temperature
        thetas = torch.linspace(-0.1, 0.8, 10, dtype=torch.float64)
        mu_vals = default_baseline_mobility(thetas, torch.zeros_like(thetas), torch.zeros_like(thetas))
        self.assertTrue(torch.all(mu_vals[:-1] > mu_vals[1:]))

        # 2. Negative differential conductance under strong self-heating / weak heatsink
        cfg_sh = copy.deepcopy(self.cfg)
        cfg_sh["solver"]["nx"] = 13
        cfg_sh["solver"]["ny"] = 13
        cfg_sh["solver"]["steps"] = 6
        cfg_sh["solver"]["end_time_nd"] = 1.5
        cfg_sh["solver"]["joule_scale"] = 1.6
        cfg_sh["boundary_conditions"]["biot_heatsink"] = 0.08
        sim = SiCMOSFETSimulator(cfg_sh)

        id_mid = sim.simulate(vds_V=10.0, vgs_V=12.0, tamb_K=300.0).current_id[-1].item()
        id_high = sim.simulate(vds_V=24.0, vgs_V=12.0, tamb_K=300.0).current_id[-1].item()
        self.assertLess(id_high, id_mid, f"Expected self-heating NDC: Id(24V)={id_high} < Id(10V)={id_mid}")

    def test_end_to_end_autograd_and_checkpointing(self) -> None:
        cfg_g = copy.deepcopy(self.cfg)
        cfg_g["solver"]["nx"] = 11
        cfg_g["solver"]["ny"] = 11
        cfg_g["solver"]["steps"] = 3
        sim = SiCMOSFETSimulator(cfg_g)

        def loss_fn(beta_val: torch.Tensor, use_ckpt: bool) -> torch.Tensor:
            sim.cfg["solver"]["use_checkpoint"] = use_ckpt
            law = lambda th, sh, em: torch.clamp(1.0 + beta_val * th + 0.1 * sh, min=0.05)
            out = sim.simulate(vds_V=8.0, vgs_V=12.0, tamb_K=320.0, coupling_fn=law)
            return out.current_id.sum() + 0.5 * out.temp_sensors.sum() + 10.0 * (out.surface_disp_y ** 2).sum()

        beta = torch.tensor(-0.4, dtype=torch.float64, requires_grad=True)
        l_std = loss_fn(beta, False)
        grad_std = torch.autograd.grad(l_std, beta)[0].item()

        beta_ckpt = torch.tensor(-0.4, dtype=torch.float64, requires_grad=True)
        l_ckpt = loss_fn(beta_ckpt, True)
        grad_ckpt = torch.autograd.grad(l_ckpt, beta_ckpt)[0].item()

        eps = 1e-6
        with torch.no_grad():
            l_p = loss_fn(torch.tensor(-0.4 + eps, dtype=torch.float64), False).item()
            l_m = loss_fn(torch.tensor(-0.4 - eps, dtype=torch.float64), False).item()
        grad_fd = (l_p - l_m) / (2.0 * eps)

        self.assertAlmostEqual(grad_std, grad_ckpt, places=10)
        self.assertAlmostEqual(grad_std, grad_fd, delta=1e-5 * max(1.0, abs(grad_fd)))


if __name__ == "__main__":
    unittest.main()
