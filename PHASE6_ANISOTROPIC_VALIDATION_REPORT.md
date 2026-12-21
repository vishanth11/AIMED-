# Phase 6 anisotropic material validation

The crystal-axis tensor uses hexagonal 4H-SiC stiffness near room temperature from the Brillouin scattering reference. Values in GPa are C11 501±4, C12 111±5, C13 52±9, C33 553±4, and C44 163±4 using the uncertainty amounts encoded in the repository. C66 is derived as 195 GPa. Material parameter covariances and validity over the full operating temperature range are unverified. [Kamitani et al.](https://doi.org/10.1063/1.366100)

The implementation uses engineering Voigt order xx, yy, zz, yz, xz, xy. It builds the fourth-order stiffness, transforms by four rotation factors and maps back to Voigt form. Crystal-to-device and device-to-lab rotations compose through matrix multiplication and are checked for orthogonality and handedness. The smallest engineering-matrix eigenvalue is 163 GPa. Analytic stress transformation, principal stress invariance and elastic energy invariance are tested. Full compliance is available in the numerical artifact. The reduced plane-strain output now includes the out-of-plane normal thermal term and its in-plane shear contribution. The legacy PDE stencil still omits some rotated normal/shear couplings. General 3D boundary-value reconstruction remains open.

| Parameter group | Configured value | Provenance and validation |
| --- | --- | --- |
| Isotropic benchmark elastic reduction | E 410 GPa, ν 0.19 in aimed.yaml and ν 0.14 in legacy reconstruction | Reduced reference choices, not a validated device-specific tensor or uncertainty distribution |
| Thermal expansion | 4.2×10⁻⁶ K⁻¹ | Scalar reference. Axial/basal temperature dependence and uncertainty unresolved |
| Conductivity | 370 W/(m·K) | Scalar reference. Package interfaces and directional/T dependence unvalidated |
| Density and heat capacity | 3210 kg/m³, 690 J/(kg·K) | Constant reference inputs with device-specific range and uncertainty unresolved |
| Electrical reference | Mobility 950 cm²/(V·s), temperature exponent 1.8, field scale 2×10⁵ V/cm, relative permittivity 9.7 | Reduced reference inputs with orientation, doping and inversion layer calibration unavailable |
| Threshold model | 2.5 V and −0.004 V/K | Benchmark defaults, device transfer curves cannot establish separate mobility and threshold transport effects |
| Coupling coefficients | a1 −0.45, a2 0.35, a3 −0.12 dimensionless | Planted synthetic coefficients with no experimental uncertainty, orientation or validity range |

Besides the Brillouin tensor, the table records repository inputs and their provenance limitations. A bulk property catalog provides context for specimen-specific validation. Physical transport attribution requires matched transfer/output characteristics and an independent contact and threshold analysis across loading directions and temperatures. [Ioffe SiC property index](https://www.ioffe.ru/SVA/NSM/Semicond/SiC/) · [Configured benchmark](configs/aimed.yaml)
