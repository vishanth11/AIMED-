"""Tests for the context-aware Gemini-style reasoning assistant routes."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from starlette.testclient import TestClient

from backend.app import create_app
from backend.config import get_backend_config


class TestAssistantRoutes(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        root = Path(self._td.name)
        cfg = get_backend_config(db_path=root / "test.sqlite3", storage_dir=root / "assets")
        self.app = create_app(cfg)
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.app.state.ctx.conn.close()
        self._td.cleanup()

    def test_assistant_status_and_device_reasoning(self) -> None:
        st = self.client.get("/api/v1/assistant/status")
        self.assertEqual(st.status_code, 200)
        self.assertTrue(st.json()["data"]["available"])

        resp = self.client.post(
            "/api/v1/assistant/reason",
            json={
                "message": "Why does Fin channel matter here?",
                "context": {
                    "page": "device",
                    "device_id": "finfet",
                    "selected_region": "Fin channel",
                },
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()["data"]
        self.assertTrue(data["thinking_steps"])
        self.assertIn("FinFET", data["what_is_happening"])
        self.assertTrue(data["why_it_is_happening"])
        self.assertTrue(data["suggestions"])

    def test_lab_simulation_reasoning(self) -> None:
        resp = self.client.post(
            "/api/v1/assistant/reason",
            json={
                "message": "Explain what is happening and why",
                "context": {
                    "page": "lab",
                    "lab_config": {
                        "vds_V": 12,
                        "vgs_V": 15,
                        "tamb_K": 400,
                        "top_traction_MPa": 40,
                        "side_mode": "clamped",
                    },
                },
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()["data"]
        self.assertIn("400", data["what_is_happening"])
        self.assertIn("clamped", data["why_it_is_happening"].lower())

    def test_unique_chip_blueprints_in_catalog(self) -> None:
        cat = self.client.get("/api/v1/library/devices?limit=50").json()["data"]["items"]
        chip_shapes = [
            tuple((s.get("x"), s.get("y"), s.get("width"), s.get("height")) for s in d.get("geometry_blueprint", {}).get("shapes", []))
            for d in cat
            if d.get("category") in ("chip_architecture", "integration_architecture", "memory_cell")
        ]
        self.assertEqual(len(chip_shapes), 17)
        self.assertEqual(len(set(chip_shapes)), 17, "Every memory/chip/integration design must have a distinct blueprint")
