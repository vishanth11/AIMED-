"""Three-dimensional linear elasticity in engineering Voigt convention."""

import numpy as np

VOIGT = ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))


def hexagonal_stiffness(c11, c12, c13, c33, c44):
    """Return crystal-axis stiffness in GPa, with the c axis along z."""
    matrix = np.array([
        [c11, c12, c13, 0, 0, 0],
        [c12, c11, c13, 0, 0, 0],
        [c13, c13, c33, 0, 0, 0],
        [0, 0, 0, c44, 0, 0],
        [0, 0, 0, 0, c44, 0],
        [0, 0, 0, 0, 0, (c11 - c12) / 2],
    ], dtype=float)
    if not np.isfinite(matrix).all() or np.min(np.linalg.eigvalsh(matrix)) <= 0:
        raise ValueError("Elastic stiffness must be finite and positive definite.")
    return matrix


def rotate_stiffness(matrix, rotation):
    """Rotate crystal stiffness into the destination frame; rows are destination axes."""
    rotation = np.asarray(rotation, dtype=float)
    if (rotation.shape != (3, 3) or not np.allclose(rotation @ rotation.T, np.eye(3), atol=1e-10)
            or not np.isclose(np.linalg.det(rotation), 1, atol=1e-10)):
        raise ValueError("Rotation must be a proper orthogonal 3D matrix.")
    tensor = np.empty((3, 3, 3, 3))
    for a, (i, j) in enumerate(VOIGT):
        for b, (k, l) in enumerate(VOIGT):
            tensor[i, j, k, l] = tensor[j, i, k, l] = tensor[i, j, l, k] = tensor[j, i, l, k] = matrix[a, b]
    rotated = np.einsum("ai,bj,ck,dl,ijkl->abcd", rotation, rotation, rotation, rotation, tensor, optimize=True)
    return np.array([[rotated[i, j, k, l] for k, l in VOIGT] for i, j in VOIGT])


def reconstruct_tensor(matrix, strain, thermal_strain=None):
    """Use all measured/inferred strain components in a common frame.

    Strain uses tensor shear, stiffness uses engineering shear, and output is in MPa.
    Thermal strain must already account for the specimen temperature and orientation.
    """
    strain = np.asarray(strain, dtype=float)
    if (strain.shape[-2:] != (3, 3) or not np.isfinite(strain).all()
            or not np.allclose(strain, np.swapaxes(strain, -1, -2), atol=1e-12, rtol=0)):
        raise ValueError("Expected a finite symmetric strain tensor.")
    elastic = strain
    if thermal_strain is not None:
        thermal = np.asarray(thermal_strain, dtype=float)
        if (thermal.shape[-2:] != (3, 3) or not np.isfinite(thermal).all()
                or not np.allclose(thermal, np.swapaxes(thermal, -1, -2), atol=1e-12, rtol=0)):
            raise ValueError("Thermal strain must be a finite symmetric tensor.")
        elastic = strain - np.broadcast_to(thermal, strain.shape)
    vector = np.stack([elastic[..., i, j] * (1 if i == j else 2) for i, j in VOIGT], axis=-1)
    stress = np.empty_like(elastic)
    components = 1000 * (vector @ matrix.T)
    for k, (i, j) in enumerate(VOIGT):
        stress[..., i, j] = stress[..., j, i] = components[..., k]
    principal = np.linalg.eigvalsh(stress)
    return {"strain": strain, "stress_MPa": stress, "hydrostatic_MPa": np.trace(stress, axis1=-2, axis2=-1) / 3,
            "principal_MPa": principal, "max_shear_MPa": (principal[..., -1] - principal[..., 0]) / 2}


def propagate_strain_covariance(matrix, covariance):
    """Map engineering-strain covariance to six-component stress covariance in MPa²."""
    covariance = np.asarray(covariance, dtype=float)
    if covariance.shape != (6, 6) or not np.isfinite(covariance).all():
        raise ValueError("Expected a finite six-component strain covariance.")
    tolerance = 1e-12 * np.max(np.abs(covariance))
    if (not np.allclose(covariance, covariance.T, rtol=0, atol=tolerance)
            or np.min(np.linalg.eigvalsh(covariance)) < -tolerance):
        raise ValueError("Strain covariance must be finite, symmetric and positive semidefinite.")
    operator = 1000 * matrix
    return operator @ covariance @ operator.T
