# AIMED Phase 5 — Mechanical Coupling & 4H-SiC Elasticity Literature Review (`MECHANICAL_COUPLING_LITERATURE_REVIEW.md`)

**Generated:** 2026-12-20
**Scope:** Primary peer-reviewed literature separating verified **4H-SiC** elasticity/piezoresistance evidence from Si/GaN/general semiconductor assumptions, and evaluating mechanical loading feasibility.

---

## 1. Primary Peer-Reviewed Evidence Matrix

| Reference & Permanent DOI | Material & Structure | Physical Domain / Method | Reported Quantitative Finding | Applicability & Limitation for AIMED |
|---|---|---|---|---|
| **Kamitani et al. (1997)**, *J. Appl. Phys.* 82, 3152–3154, [DOI: 10.1063/1.366100](https://doi.org/10.1063/1.366100) | Single-crystal `4H-SiC` & `6H-SiC` | Brillouin scattering | Hexagonal stiffness tensor: $C_{11} = 501 \pm 4\,\text{GPa}$, $C_{12} = 111 \pm 5\,\text{GPa}$, $C_{13} = 52 \pm 9\,\text{GPa}$, $C_{33} = 553 \pm 4\,\text{GPa}$, $C_{44} = 163 \pm 4\,\text{GPa}$ | **Directly applicable to 4H-SiC.** Replaces AIMED isotropic $E=410\,\text{GPa}, \nu=0.14$ approximation (`4°` off-axis wafer requires coordinate rotation) |
| **Piezoresistive Mobility Modeling (2020)**, *J. Appl. Phys.*, [DOI: 10.1063/5.0006830](https://doi.org/10.1063/5.0006830) | Cubic (`3C`) and Hexagonal (`4H/6H-SiC`) crystals | Band-splitting & effective-mass piezoresistive transport model | Uniaxial/hydrostatic strain lifts conduction-valley degeneracy and alters directional effective mass & carrier mobility $\Delta\mu(\boldsymbol{\sigma})/\mu_0$ | Supports stress-dependent mobility coupling hypothesis (`H1`/`H2`) physically in hexagonal SiC; magnitude depends on crystal orientation & temperature |
| **High-Temperature Piezoresistance in WBG (2022)**, *IEEE JEDS*, [DOI: 10.1109/JEDS.2022.3150915](https://doi.org/10.1109/JEDS.2022.3150915) | `SiC` & `GaN` semiconductors | High-temperature piezoresistance measurement | Demonstrates nonzero temperature dependence of piezoresistive coefficients ($\pi(T)$), i.e., electro-thermo-mechanical interaction | Supports testing non-zero cross-interaction ($\theta \cdot s$); coefficients differ strongly between n-type SiC and GaN 2DEG |
| **Optimal Design Considering Anisotropy (2019)**, *AIP Advances / JAP*, [DOI: 10.1063/1.5120083](https://doi.org/10.1063/1.5120083) | `4H-SiC` piezoresistive structure | Anisotropic mechanical-electrical FEM | Crystal orientation relative to principal stress axis alters sensitivity substantially | Warns against isotropic simplification or scalar hydrostatic stress substitution without orientation angle |
| **Shqair et al. (2023)**, *Microelectronics Reliability*, [DOI: 10.1016/j.microrel.2023.115081](https://doi.org/10.1016/j.microrel.2023.115081) | `4H-SiC` MOSFET power gate structure | Multi-physics thermo-mechanical FEM | Localized short-circuit / thermal-expansion strain perturbs gate oxide & channel interfacial mechanics | Package/metallization CTE mismatch dominates self-heating internal stress; FEM model rather than controlled bending I-V data |
| **Package Cycling Reliability (2021)**, *Microelectronics Reliability*, [DOI: 10.1016/j.microrel.2021.114163](https://doi.org/10.1016/j.microrel.2021.114163) | Packaged power `SiC` modules | Accelerated power/thermal cycling | Tracks $V_{th}$ and $R_{DS(on)}$ drift under die-attach / wire-bond thermomechanical fatigue | Fatigue drift confounds stress mobility unless contact & degradation hysteresis are separately controlled |

> **Critical Literature Gap:** Controlled external mechanical bending experiments with simultaneous $I_d$–$V_{ds}$–$V_{gs}$ sweeps, die temperature mapping, and full strain tensor measurement on functioning vertical `4H-SiC` power MOSFETs remain sparse compared to silicon MOSFETs or SiC MEMS pressure gauges. This gap directly motivates Phase 5's controlled factorial protocol.

---

## 2. Mechanical Loading Method Comparison (Section A1)

| Method | Stress Uniformity | Optical / Electrical Access | Thermal Interference | Specimen Integrity Risk | Assessment for AIMED |
|---|---|---|---|---|---|
| **Four-Point Bending (4PB)** | **High** (constant pure bending moment across inner span) | **High** (top die surface unobstructed for DIC/IR + microprobes) | Low if ceramic/PEEK pushers isolate heat | Moderate (brittle `4H-SiC` edge chipping if misaligned) | **Recommended for thin bare die / DBC strip** (`<= 30%` tensile fracture check required) |
| **Three-Point Bending (3PB)** | Low (sharp stress peak at center anvil) | Poor at top load anvil | Moderate (central contact heat sink) | High (local indentation crack on active channel) | Not recommended as primary gate-area rig |
| **Uniaxial Tensile / Compression** | Uniform (in gauge section) | Excellent if gripped cleanly | Low–Moderate | High grip fracture risk on brittle SiC wafers | Prefer for SiC test coupons; challenging on packaged TO-247/module |
| **Precision Package Clamp / Torque** | Non-uniform (packaging stack CTE + screw preload) | Partial (open-lid only) | High (pressure alters $R_{th}$ contact conductance!) | Low | Useful secondary intervention (`E5`), requires nuisance thermal-contact monitoring |
| **DIC (Optical Digital Image Correlation)** | Full-field 2D surface $(\varepsilon_{xx}, \varepsilon_{yy}, \varepsilon_{xy})$ | Non-contact top surface (`~5-20 um` gauge) | Requires speckle contrast stable up to `450 K` | Zero specimen damage | **Primary surface strain modality** paired with IR thermography |
| **Micro-Raman Spectroscopy** | Local (~1 um spot) subsurface phonon shift | Point/line scan only (slow for transients) | Temperature & stress both shift Raman LO peak! | Zero damage | Useful static calibration cross-check (`+/- 15-30 MPa` resolution after $T$-decoupling) |

---

## 3. Specimen Pathway Selection (Section A2)

1. **Pathway Stage 1 — Representative `4H-SiC` Coupon (`[0001]` / `4°` off-cut):** Verify elastic constants ($C_{ij}$ from Kamitani 1997), thermal expansion $\alpha(T)$, DIC strain repeatability, and pure contact/heater noise floor **without risking active devices**.
2. **Pathway Stage 2 — Bare `4H-SiC` MOSFET Die (mounted on insulated DBC/AlN carrier with Kelvin wirebonds/probes):** Best primary validation specimen because top surface allows clean DIC strain + IR thermometry + direct 4PB load without plastic mold compound obscuring internal stress.
3. **Pathway Stage 3 — Open-Lid Commercial Packaged `4H-SiC` MOSFET (`TO-247-4` / `FMF`-class):** Secondary validation for realistic packaging CTE coupling, explicitly accounting for unknown internal die-attach stiffness & package thermal impedance nuisance terms.

---

## 4. Laboratory Feasibility & Safety Review Requirement (Section A3)
All proposed bending loads, electrical biases, and chuck temperatures **must undergo supervising laboratory review** against manufacturer datasheet SOA, die thickness ($h_{\text{die}}$) Weibull flexural strength ($\sigma_f$ proof-tested on sacrificial coupons first), electrical creepage/clearance isolation from metallic load frames, and synchronized SMU/DIC/IR clock jitter calibration before energizing hardware.
