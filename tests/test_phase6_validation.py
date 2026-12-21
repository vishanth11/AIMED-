import json
import numpy as np
import pytest
from starlette.testclient import TestClient

from aimed.constitutive import hexagonal_stiffness, propagate_strain_covariance, reconstruct_tensor, rotate_stiffness
from aimed.phase6_validation import moving_block_interval, policy_trials
from aimed.stress_identifiability import discover_stress_coupling_with_uq
from aimed.thermal_registration import compare_observations
from backend.app import create_app
from backend.config import get_backend_config
from backend.design_loop_routes import attachment


def point_fixture():
    manifest = {
        "dataset_id": "phase6-fixture", "device_id": "fixture", "campaign_id": "fixture",
        "source": "SYNTHETIC_FIXTURE", "specimen_id": "synthetic-specimen", "experiment_id": "synthetic-run",
        "observable": "REGISTERED_DEVICE_PLANE", "operator": "test", "condition_ref": "synthetic",
        "calibration_ref": "synthetic", "registration_ref": "exact affine fixture",
        "time_offset_s": .5, "xy_to_device_um": [[0, 1, 0], [1, 0, 0]],
        "csv": "sensor_id,time_s,x,y,temperature_K,standard_uncertainty_K\n"
               "p,0,0.5,0.25,300,0.2\np,0.25,0.5,0.25,300.5,0.2\n",
    }
    metadata = {"device_id": "fixture", "time_values": [0., 1.], "y_coordinates": [0., 1.], "x_coordinates": [0., 1.]}
    tt, yy, xx = np.meshgrid(*[metadata[k] for k in ("time_values", "y_coordinates", "x_coordinates")], indexing="ij")
    return manifest, metadata, 299 + 2 * tt + 4 * xx + 2 * yy


def test_linear_point_registration_and_rejects_extrapolation():
    body, meta, field = point_fixture()
    report = compare_observations(body, meta, field)
    assert report["aggregate"]["rmse_K"] == 2
    assert report["by_sensor"]["p"]["temperature_rise"]["rmse_K"] == 0
    assert report["prediction_interval_coverage"] is None
    assert report["rows"][0]["x_um"] == .25
    with pytest.raises(ValueError):
        compare_observations(body | {"time_offset_s": 2}, meta, field)
    with pytest.raises(ValueError):
        compare_observations(body | {"observable": "MODULE_THERMOCOUPLE"}, meta, field)


def test_thermal_measurement_endpoint_preserves_bytes_and_ownership(tmp_path, monkeypatch):
    app = create_app(get_backend_config(tmp_path / "test.db", tmp_path / "assets"))
    body, meta, field = point_fixture()
    meta["model_id"] = "fixture-model"
    app.state.ctx.conn.execute("INSERT INTO thermal_archives VALUES (?,?,?)",
                               ("sim", "demo_user", json.dumps(meta)))
    app.state.ctx.conn.commit()
    monkeypatch.setattr("backend.thermal_routes.read_fields", lambda *_: field)
    try:
        with TestClient(app) as client:
            path = "/api/v1/thermal/simulations/sim/measurements"
            saved = client.post(path, json=body)
            assert saved.status_code == 201, saved.text
            assert client.post(path, json=body).status_code == 201
            assert len(client.get(path).json()["data"]) == 2
            assert client.get(path, headers={"X-AIMED-User": "other"}).status_code == 404
            records = app.state.ctx.conn.execute("SELECT submission FROM thermal_measurement_revisions").fetchall()
            assert all(json.loads(row["submission"])["csv"] == body["csv"] for row in records)
    finally:
        app.state.ctx.conn.close()


def test_stiffness_rotation_strain_and_covariance():
    C = hexagonal_stiffness(501, 111, 52, 553, 163)
    assert C[5, 5] == 195
    q = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]])
    strain = np.array([[.001, .0002, .0005], [.0002, -.0003, 0], [.0005, 0, .0001]])
    ref = reconstruct_tensor(C, strain)
    actual = reconstruct_tensor(rotate_stiffness(C, q), q @ strain @ q.T)
    assert ref["stress_MPa"][0, 2] != 0
    np.testing.assert_allclose(actual["stress_MPa"], q @ ref["stress_MPa"] @ q.T, atol=1e-9)
    np.testing.assert_allclose(actual["principal_MPa"], ref["principal_MPa"])
    assert np.min(np.linalg.eigvalsh(propagate_strain_covariance(C, np.eye(6)*1e-12))) > 0
    invalid_covariance = np.eye(6)*1e-12
    invalid_covariance[0, 1] = 1e-13
    with pytest.raises(ValueError):
        propagate_strain_covariance(C, invalid_covariance)
    np.testing.assert_array_equal(reconstruct_tensor(C, strain, thermal_strain=strain)["stress_MPa"], np.zeros((3, 3)))
    with pytest.raises(ValueError):
        rotate_stiffness(C, np.diag([1, 1, -1]))


def test_policy_reproduction_and_block_interval():
    one = policy_trials(trials=2)
    assert one == policy_trials(trials=2)
    assert len(one["trial_results"]) == 12
    assert moving_block_interval([True]*20, 5) == [1, 1]
    theta, stress = (values.ravel() for values in np.meshgrid([0, .2, .4], [-.5, 0, .5]))
    response = 1 - .45*theta + .35*stress - .25*theta*stress
    discovery = discover_stress_coupling_with_uq(theta, stress, response, ["one-group"] * len(response),
                                                 y_std=.002, s_std=0, n_mc=4)
    assert discovery["heldout_bootstrap_draws"] == 0
    assert discovery["heldout_group_nrmse_mean"] is None


def test_physical_campaign_requires_provenance():
    metadata = {"source": "OPERATOR_SUPPLIED_MEASUREMENT", "dataset_id": "test", "sensor": "sensor-id",
                "csv": "test fixture, not a measurement submission", "calibration": "fixture"}
    with pytest.raises(ValueError, match="specimen_id"):
        attachment(metadata)
    metadata.update(specimen_id="fixture", experiment_id="fixture", acquired_at="2026-06-01T13:00:00",
                    condition_ref="fixture", raw_parent_ref="fixture")
    with pytest.raises(ValueError, match="time zone"):
        attachment(metadata)
    saved = attachment(metadata | {"acquired_at": "2026-06-01T13:00:00+00:00"})
    assert saved["experiment_id"] == "fixture"
    assert len(saved["sha256"]) == 64
