import math

import numpy as np
import pytest

from aimed.p0_discovery import basis, fisher
from aimed.p0_fixture import config_from
from backend.p0_routes import run


def case(scenario, **kwargs):
    return run(config_from({"scenario": scenario, **kwargs}))


def test_identifiable_support_coefficients_and_reproducibility(monkeypatch):
    from backend import p0_routes

    fit = p0_routes.fit_observations
    evaluate = p0_routes.evaluate
    events = []

    def fit_only_observations(train, selection, **metadata):
        assert set(metadata) == {"noise", "library", "algorithm", "seed", "domain"}
        assert all(len(split) == 2 for split in (train, selection))
        result = fit(train, selection, **metadata)
        events.append("fit")
        return result

    def score_after_fit(result, test):
        assert events.pop() == "fit"
        return evaluate(result, test)

    monkeypatch.setattr(p0_routes, "fit_observations", fit_only_observations)
    monkeypatch.setattr(p0_routes, "evaluate", score_after_fit)
    result = case("identifiable")
    assert result == case("identifiable")
    assert result["diagnostics"]["fisher"]["rank"] == 4
    assert result["evaluation"]["support"]["exact"]
    assert result["evaluation"]["mean_absolute_coefficient_error"] < .02
    assert result["diagnostics"]["selected"]["test_rmse"] < .015
    assert result["diagnostics"]["selected"]["admissible"]
    assert result["diagnostics"]["coefficient_intervals"]
    assert case("noisy", seed=44)["diagnostics"]["selected"]["test_rmse"] < .1


def test_confounded_combination_is_not_a_unique_stress_fit():
    row = case("confounded")
    diagnostic = row["diagnostics"]
    assert diagnostic["fisher"]["rank"] == 3
    assert diagnostic["fisher"]["condition"] is None
    assert math.isfinite(diagnostic["fisher"]["regularized_condition"])
    assert "a₁ + 2a₂" in diagnostic["design_alias"]
    assert diagnostic["alias_witness"]["maximum_training_prediction_gap"] < 1e-14
    assert row["validation_status"] == "INSUFFICIENT_INFORMATION_FOR_STRESS_DISCOVERY"
    assert diagnostic["coefficient_intervals"] == []
    assert row["evaluation"]["coefficients"] == []
    additive = next(c for c in diagnostic["candidates"] if c["name"] == "Additive")
    assert additive["coefficients"] is None


def test_near_confounded_has_large_uncertainty_despite_full_rank():
    full = case("identifiable")["diagnostics"]
    near = case("near")["diagnostics"]
    assert near["fisher"]["rank"] == 4
    assert near["fisher"]["condition"] > 100 * full["fisher"]["condition"]
    assert near["fisher"]["standard_errors"][2] > 5 * full["fisher"]["standard_errors"][2]
    assert abs(near["fisher"]["correlation"][1][2]) > .99
    assert not near["stress_gate_passed"]


def test_d_optimal_intervention_refits_and_keeps_same_independent_test():
    result = run(config_from({"scenario": "confounded"}), True)
    first, last = result["before"], result["after"]
    assert len(result["recommendations"]) == 24
    assert first["diagnostics"]["fisher"]["rank"] == 3
    assert last["diagnostics"]["fisher"]["rank"] == 4
    assert last["evaluation"]["support"]["exact"]
    assert last["evaluation"]["relative_equation_error"] < first["evaluation"]["relative_equation_error"]
    key = lambda row: [(i["theta"], i["stress"], i["observed"]) for i in row["evaluation"]["heldout"]]
    assert key(first) == key(last)
    assert first["dataset_id"] != last["dataset_id"]


def test_finite_difference_sensitivity_and_wrong_model_fit():
    x = np.array([[.1, -.3], [.3, .1], [.2, .6], [.5, -.5]])
    X = basis(x)[:, :4]
    coeff = np.array([.98, -.4, .3, -.15])
    epsilon = 1e-6
    fd = np.column_stack([(X @ (coeff + epsilon*d)-X @ (coeff-epsilon*d))/(2*epsilon) for d in np.eye(4)])
    np.testing.assert_allclose(fd, X, atol=1e-9)
    np.testing.assert_allclose(fisher(X, .1)["matrix"], X.T @ X / .01)
    wrong = case("incorrect")["diagnostics"]
    assert wrong["selected"]["train_rmse"] < .01
    assert wrong["selected"]["test_rmse"] > wrong["selected"]["train_rmse"]
    assert not wrong["selected_stress_interaction"]
    assert not case("insufficient")["diagnostics"]["stress_gate_passed"]


def test_backend_response_and_bad_config(tmp_path):
    from starlette.testclient import TestClient
    from backend.app import create_app
    from backend.config import get_backend_config

    app = create_app(get_backend_config(tmp_path / "p0.db", tmp_path / "assets"))
    try:
        with TestClient(app) as client:
            path = "/api/v1/research/p0"
            assert client.get(path + "/scenarios").status_code == 200
            rejected = client.post(path + "/run", json={"scenario": "unknown"})
            assert rejected.status_code == 400
            response = client.post(path + "/run", json={"scenario": "identifiable"})
            assert response.status_code == 200
            assert response.json()["data"]["provenance"] == "SYNTHETIC_PLANTED_LAW"
    finally:
        app.state.ctx.conn.close()
