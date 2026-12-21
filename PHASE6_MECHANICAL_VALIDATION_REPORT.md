# Phase 6 mechanical validation

The new constitutive function accepts a complete symmetric strain tensor in a common frame, optionally subtracts thermal strain, and returns a full stress tensor in MPa, the trace divided by three, principal stresses and maximum shear. It propagates a supplied engineering-strain covariance through the linear stress operator. The existing inverse displacement solver supplies a reduced 2D reconstruction. Its out-of-plane kinematics are imposed assumptions.

For the analytical check, prescribed uniaxial pure-bending stress varies linearly through depth as M y/I. An independently specified compliance conversion supplies the tensor strain. Reconstructing it yielded maximum normal-stress error 7.11×10⁻¹⁵ MPa and hydrostatic error 3.55×10⁻¹⁵ MPa. This tests the constitutive implementation. The reduced displacement solver's separate 7/11/15 mesh sensitivity produced channel hydrostatic stresses 12.68/12.52/13.44 MPa and equilibrium residuals 0.354/0.386/0.416 MPa/µm under the prescribed synthetic load. These data do not demonstrate mesh convergence. Corner and boundary effects and the model's reduced kinematics remain relevant. [Machine-readable numerical results](results_phase6/validation.json)

| Method | Required calibration and scope |
| --- | --- |
| Four-point bending | Independent dimension and load calibration, fixture compliance, contact/slip checks, spatial registration and measured strain. The analytical center-span stress assumes appropriate beam geometry and loading. |
| Strain gauges | Known gauge factor, orientation, gauge footprint, thermal compensation and measured bandwidth. Surface readings provide constrained strain observations. |
| DIC | Calibrated optics and scale, registered fiducials, rigid-body checks, speckle stability, frame timing and subset size. Out-of-plane motion can contaminate 2D DIC. |
| Polarized Raman | Stress and temperature calibration on the actual crystal orientation, reported modes, spectral drift, sampling footprint/depth, laser-heating check and temperature cross-sensitivity. |
| Independent diffraction | Reference lattice spacing, diffraction geometry and orientation, gauge volume, temperature correction, and an uncertainty budget. |

Record spatial footprint, effective sampling interval, repeatability and calibration for the instrument actually used. Loading alone cannot supply hydrostatic stress. A single surface displacement, strain channel or phonon shift cannot recover six stress components. No controlled hardware stress or displacement measurements were available to validate the inverse problem. [4H-SiC polarized Raman strain study](https://www.jstage.jst.go.jp/article/jsmemm/2018/0/2018_GS0201/_article/-char/en) · [4H/6H SiC elastic measurements](https://doi.org/10.1063/1.366100)
