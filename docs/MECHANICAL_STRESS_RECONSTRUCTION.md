# Mechanical Stress Reconstruction and 4H-SiC Anisotropic Elasticity

## 1. Scientific Role

Direct internal channel stress tensors are **not observable** in non-destructive 4H-SiC MOSFET experiments. Applied fixture loads, four-point bending moments, and surface Digital Image Correlation (DIC) strains are boundary quantities rather than channel hydrostatic stress $\sigma_h$. Therefore, `src/aimed/mechanical_reconstruction.py` implements an inverse thermo-elasticity and constitutive reconstruction engine that infers internal 2D stress fields and channel hydrostatic stress with propagated Monte Carlo uncertainty.

## 2. Anisotropic 4H-SiC Constitutive Model

Elastic constants follow resonant ultrasound spectroscopy measurements by Kamitani et al. (1997), DOI `10.1063/1.366100`:

| Constant | Nominal (GPa) | Reported Experimental Uncertainty (GPa) |
|---|---:|---:|
| $C_{11}$ | 501.0 | $\pm 4.0$ |
| $C_{12}$ | 111.0 | $\pm 5.0$ |
| $C_{13}$ | 52.0 | $\pm 9.0$ |
| $C_{33}$ | 553.0 | $\pm 4.0$ |
| $C_{44}$ | 163.0 | $\pm 4.0$ |

`build_4h_sic_constitutive_2d` transforms the 3D hexagonal stiffness tensor by crystal offcut angle (default $4.0^\circ$ for commercial 4H-SiC wafers, `c_axis_4deg_offcut`) and reduces it under either:

- `plane_strain` ($\varepsilon_{zz} = 0$, appropriate for thick substrate/die constraints), where $\sigma_{zz}$ is recovered from the 3D stiffness coupling $C_{13}, C_{23}$ and thermal strain, or
- `plane_stress` ($\sigma_{zz} = 0$, thin unrestrained coupon approximation), or
- `isotropic_approx` ($E = 410\text{ GPa}$) for modeling-assumption sensitivity audits.

In every case, channel hydrostatic stress is computed explicitly as:

$$\sigma_h = \frac{\sigma_{xx} + \sigma_{yy} + \sigma_{zz}}{3}$$

## 3. Coordinate Registration and Inverse Surface-Strain Assimilation

`CoordinateRegistration` stores and validates invertible transformations between:

- optical DIC pixel coordinates (`dic_origin_px`, `dic_scale_um_per_px`, `dic_rotation_deg`),
- mechanical fixture frame offsets (`fixture_offset_mm`), and
- physical 2D device domain coordinates (`device_domain_um`).

When surface strain $\varepsilon_{xx,\text{surf}}$ is supplied, `reconstruct_stress_field` solves a regularized 3-step Gauss-Newton inverse problem to infer equivalent bending load from measured surface strain before propagating 2D elasticity equilibrium.

## 4. Verified Benchmark Results (`dT = 75 K`, `4PB = 40 MPa`)

From `results_phase5/reports/phase5_report.json`:

| Constitutive Mode | Orientation | Channel $\sigma_h$ (MPa) | MC SD (MPa) | 90% MC Interval (MPa) | Mode $\Delta$ RMSE (MPa) | Eq. Residual (MPa/$\mu$m) |
|---|---|---:|---:|---|---:|---:|
| `plane_strain` | `c_axis_4deg_offcut` | 17.8348 | 3.6950 | `[13.5986, 24.8609]` | 12.2580 | 1.9522 |
| `plane_strain` | `isotropic_approx` | 16.2248 | 4.9519 | `[11.0385, 24.4161]` | 7.5081 | 1.8631 |
| `plane_stress` | `c_axis_4deg_offcut` | 12.1019 | 4.8181 | `[5.9990, 18.6235]` | 12.2580 | 1.5176 |

Inverse surface-strain recovery check (`target_surface_strain_xx = 0.00046941228408823937`):

- `inferred_bending_MPa = 40.0` (exact recovery of applied load),
- `recovered_channel_sigma_h_MPa = 17.8348`,
- `surface_strain_residual = 0.0`.

## 5. Limitations and Honesty Disclosure

- `mode_delta_rmse` between `plane_strain` and `plane_stress` is `12.2580 MPa` for 4H-SiC (`c_axis_4deg_offcut`), proving that out-of-plane boundary assumption is a structural modeling uncertainty that must remain explicit.
- All outputs are labeled as model-reconstructed internal fields with propagated material/boundary uncertainty, never direct internal sensor readings.
