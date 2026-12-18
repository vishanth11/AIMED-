from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from starlette.testclient import TestClient

from aimed.models import run_simulation
from backend.app import create_app
from backend.config import get_backend_config
import backend.research_routes as research_routes


ROOT = Path(__file__).resolve().parents[1]


class TestResearchRoutes(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        temp_path = Path(self.temp_dir.name)
        self.app = create_app(
            get_backend_config(
                db_path=temp_path / "test.sqlite3",
                storage_dir=temp_path / "assets",
            )
        )
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.app.state.ctx.conn.close()
        self.temp_dir.cleanup()

    def test_saved_equations_and_evidence_keep_source_provenance(self) -> None:
        phase1_report = json.loads((ROOT / "data/phase1_reference_report.json").read_text(encoding="utf-8"))
        phase1 = self.client.get("/api/v1/research/discovery/phase1?noise_index=0&method=pysindy").json()["data"]
        self.assertEqual(phase1["source_file"], "data/phase1_reference_report.json")
        self.assertEqual(phase1["recovered_equation"], phase1_report["noise"][0]["equation"]["expression"])
        self.assertEqual(phase1["planted_equation"], phase1_report["noise"][0]["equation"]["true_expression"])

        phase2 = self.client.get("/api/v1/research/discovery/phase2").json()["data"]
        self.assertFalse(phase2["available"])
        self.assertIn("no standalone recovered-equation", phase2["unavailable_reason"])

        aimed_report = json.loads((ROOT / "results_final/reports/final_report.json").read_text(encoding="utf-8"))
        aimed = self.client.get("/api/v1/research/discovery/aimed?method=pysr").json()["data"]
        self.assertEqual(aimed["recovered_equation"], aimed_report["stage1_hybrid"]["pysr_expr"])
        self.assertEqual(aimed["planted_equation"], aimed_report["true_expr"])
        self.assertIsNone(aimed["noise_level"])

        evidence = self.client.get("/api/v1/research/evidence").json()["data"]
        self.assertEqual(evidence["sources"]["phase2"]["file"], "results/report.json")
        self.assertEqual(
            {item["design"] for item in evidence["phase2"]["confounding"]},
            {"passive", "intervention"},
        )
        self.assertTrue(evidence["aimed_validation"])

    def test_benchmark_simulation_uses_physical_inputs_and_solver(self) -> None:
        with patch.object(research_routes, "run_simulation", wraps=run_simulation) as solver:
            response = self.client.post(
                "/api/v1/simulation/benchmark",
                json={
                    "vds_V": 8,
                    "vgs_V": 12,
                    "tamb_K": 300,
                    "side_mode": "free",
                    "top_traction_MPa": 0,
                },
            )
        self.assertEqual(response.status_code, 200)
        solver.assert_called_once()
        self.assertEqual(solver.call_args.args[0], "FULL")
        condition = solver.call_args.args[1]
        self.assertEqual((condition.vds_V, condition.vgs_V, condition.tamb_K), (8.0, 12.0, 300.0))
        result = response.json()["data"]
        self.assertEqual(result["condition_units"], ["V", "V", "K", "MPa"])
        self.assertEqual(result["mode"], "FULL")
        self.assertEqual(len(result["fields"][0]), 3)
        self.assertEqual(len(result["fields"][0][1]), 7)
        self.assertEqual(result["time"][-1], 0.4)

        invalid = self.client.post(
            "/api/v1/simulation/benchmark",
            json={"bias": 0.85, "ambient": 0, "bend": 0},
        )
        self.assertEqual(invalid.status_code, 400)
