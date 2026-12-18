"""AIMED: Active Identifiability-Aware Multi-Physics Equation Discovery."""

from .config import load_config, apply_profile, compute_scales, PARAMETER_PROVENANCE
from .simulator import SiCMOSFETSimulator, CouplingLaw, SimulationOutput
from .models import (
    COUPLING_GRAPH,
    ModelSpec,
    ModelSimulationResult,
    get_model_spec,
    run_simulation,
    compare_model_a_vs_b,
)

__all__ = [
    "load_config",
    "apply_profile",
    "compute_scales",
    "PARAMETER_PROVENANCE",
    "SiCMOSFETSimulator",
    "CouplingLaw",
    "SimulationOutput",
    "COUPLING_GRAPH",
    "ModelSpec",
    "ModelSimulationResult",
    "get_model_spec",
    "run_simulation",
    "compare_model_a_vs_b",
]
