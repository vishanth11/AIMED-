import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch
from starlette.testclient import TestClient

from aimed.config import load_config
from aimed.simulator import SiCMOSFETSimulator
from backend.app import create_app
from backend.config import get_backend_config
from backend.experimental_design import COLUMNS, design

THERMAL = "/api/v1/thermal/simulations"
DESIGN = "/api/v1/experimental-design"


def fixture(dataset, theta, stress):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(COLUMNS)
    for i, (t, s) in enumerate(zip(theta, stress)):
        writer.writerow([i, t, s, 1 - .4 * t + .35 * s - .12 * t * s, .01, .005])
    return {"csv": stream.getvalue(), "dataset_id": dataset, "sensor": "Synthetic test fixture",
            "calibration": "Dimensionless synthetic model", "source": "SIMULATED"}


class Phase5Labs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        app = create_app(get_backend_config(root / "test.db", root / "assets"))
        self.addCleanup(app.state.ctx.conn.close)
        self.client = TestClient(app)

    def post(self, path, body):
        response = self.client.post(path, json=body)
        self.assertTrue(response.is_success, response.text)
        return response.json()["data"]

    def test_transient_api_matches_archive(self):
        meta = self.post(THERMAL, {"cooling": True})
        base = f"{THERMAL}/{meta['simulation_id']}"
        raw = self.client.get(base + "/npz")
        self.assertEqual(raw.status_code, 200)
        with np.load(io.BytesIO(raw.content), allow_pickle=False) as archive:
            fields = archive["temperature_fields"]
            self.assertEqual(list(fields.shape), meta["shape"])
            self.assertEqual(json.loads(str(archive["metadata"])), meta)
            self.assertTrue(np.all(fields[0] == 300))
            np.testing.assert_allclose(fields.max(axis=(1, 2)), meta["history"]["max"])
            np.testing.assert_allclose(fields.min(axis=(1, 2)), meta["history"]["min"])
            np.testing.assert_allclose(fields.mean(axis=(1, 2)), meta["history"]["mean"])
            off_index = meta["time_values"].index(meta["power_off_time_s"])
            self.assertGreater(fields[off_index].max(), fields[-1].max())
            self.assertGreater(fields[off_index].max(), fields[0].max())
            frame = self.client.get(base + f"/frame?index={off_index}").json()["data"]
            np.testing.assert_array_equal(frame, fields[off_index])
            point = self.client.get(base + "/point?x=1&y=2").json()["data"]
            np.testing.assert_array_equal(point, fields[:, 2, 1])
            csv_file = self.client.get(base + f"/csv?index={off_index}")
            exported = list(csv.DictReader(io.StringIO(csv_file.text)))
            np.testing.assert_array_equal([float(r["temperature_K"]) for r in exported], fields[off_index].ravel())
        self.assertEqual(self.client.get(base + "/frame?index=-1").status_code, 400)
        self.assertEqual(self.client.get(base, headers={"X-AIMED-User": "other"}).status_code, 404)

    def test_zero_bias_preserves_uniform_ambient(self):
        meta = self.post(THERMAL, {"vds_V": 0, "tamb_K": 325, "resolution": 11, "duration_us": .5})
        self.assertEqual(meta["shape"], [25, 11, 11])
        self.assertAlmostEqual(meta["time_values"][-1], .5e-6)
        np.testing.assert_allclose(meta["history"]["min"], 325, atol=1e-8)
        np.testing.assert_allclose(meta["history"]["max"], 325, atol=1e-8)

    def test_insulated_cosine_diffusion(self):
        # One insulated spatial cosine has closed-form decay and zero mean.
        def run(width, dt, discrete):
            solver = SiCMOSFETSimulator(load_config(), nx=width, ny=5)
            wave = torch.cos(torch.pi * solver.xx / solver.lx_nd)
            value = wave
            end = .1
            for _ in range(round(end / dt)):
                value = solver.step_thermal(value, torch.ones_like(value), torch.zeros_like(value), dt, 0, 0)
            if discrete:
                eigenvalue = 4 * np.sin(np.pi / (2 * (width - 1)))**2 / solver.hx**2
            else:
                eigenvalue = (np.pi / solver.lx_nd)**2
            expected = wave * np.exp(-eigenvalue * end)
            integrated = torch.trapezoid(torch.trapezoid(value, dx=solver.hx, dim=1), dx=solver.hy)
            self.assertAlmostEqual(float(integrated), 0, places=10)
            return float(torch.max(torch.abs(value - expected)))

        self.assertLess(run(9, .005, True), .6 * run(9, .01, True))
        self.assertLess(run(17, .001, False), .6 * run(9, .001, False))

    def test_human_gated_synthetic_loop(self):
        operator = {"operator": "Fixture operator"}
        baseline = fixture("baseline-fixture", [.1] * 6, [0] * 6)
        configuration = {"device_id": "synthetic-sic", "limits": {
            "reference": "Synthetic fixture bounds", "theta": [0, .3], "s_recon": [-.4, .4],
        }}
        record = self.post(DESIGN, baseline | operator | configuration)
        base = f"{DESIGN}/{record['campaign']}"

        def action(name, **body):
            return self.post(base, operator | {"action": name} | body)["events"][-1]

        followup = fixture("followup-fixture", [.2, .2, .1, .1, .2, .1], [.3, -.3, -.3, .3, .2, -.2])
        denied = self.client.post(base, json=operator | {"action": "upload"} | followup)
        self.assertEqual(denied.status_code, 409)
        ranked = action("recommend", candidates=[{"theta": .2, "s_recon": .3}, {"theta": .2, "s_recon": -.3},
                                                  {"theta": .2, "s_recon": .5}])
        excluded = self.client.post(base, json=operator | {"action": "approve", "experiment_id": "candidate-3",
                                                            "procedure_ref": "SYNTHETIC TEST ONLY", "verified": True})
        self.assertEqual(excluded.status_code, 400)
        choice = ranked["payload"]["policy_picks"]["D"]
        action("approve", experiment_id=choice, procedure_ref="SYNTHETIC TEST ONLY", verified=True)
        action("await")
        upload = action("upload", **followup)
        self.assertEqual(upload["payload"]["csv"], followup["csv"])
        denied = self.client.post(base, json=operator | {"action": "validate", "quality_checked": True,
                                                        "theta_tolerance": 0, "stress_tolerance": 0})
        self.assertEqual(denied.status_code, 400)
        action("validate", theta_tolerance=.11, stress_tolerance=.61, quality_checked=True)
        result = action("analyze")
        self.assertEqual(result["payload"]["source"], "SIMULATED")
        self.assertGreater(result["payload"]["fim_rank_change"], 0)
        self.assertEqual(action("close")["state"], "CLOSED")

    def test_policy_ranking_under_noise_and_confounding(self):
        theta = np.repeat([.01, .1, .2], 5)
        grid = [{"theta": t, "s_recon": s} for t in [.01, .1, .2] for s in [-.3, 0, .3]]
        for seed in range(5):
            rng = np.random.default_rng(seed)
            stress = theta + rng.normal(0, 1e-5, len(theta))
            y = 1 - .4 * theta + .35 * stress + rng.normal(0, .01, len(theta))
            data = np.column_stack([np.arange(len(theta)), theta, stress, y,
                                     np.full(len(theta), .01), np.full(len(theta), .003)])
            scored = design(data, grid, seed=seed)
            rows = {c["experiment_id"]: c for c in scored["candidates"]}
            picks = {key: rows[value] for key, value in scored["policy_picks"].items()}
            self.assertGreaterEqual(picks["D"]["logdet"], picks["random"]["logdet"])
            self.assertGreaterEqual(picks["D"]["logdet"], picks["grid_center"]["logdet"])
            self.assertLessEqual(picks["A"]["a_opt_trace"], picks["random"]["a_opt_trace"])
