# AIMED Phase 5 — Controlled Electro-Thermo-Mechanical Coupling Experiment Protocol (`PHASE5_CONTROLLED_COUPLING_EXPERIMENT.md`)

**Generated:** 2026-12-20
**Primary Hypothesis Question:** Can mechanical stress produce an independently identifiable contribution to 4H-SiC MOSFET electrical transport beyond temperature ($H_0$), additive stress ($H_1$), coupled $\theta \cdot s$ interaction ($H_2$), or contact resistance ($R_c(T, F)$)?

---

## 1. Orthogonalized Factorial Campaign Design (Runs `E0–E5`)

To break passive heating-stress collinearity without inventing arbitrary unreviewed hardware prescriptions, condition setpoints must be chosen within verified specimen ratings and randomized/blocked in acquisition order:

| Run Code | Thermal State ($T_{\text{chuck}}$) | Mechanical State ($F_{\text{4PB}}$ / Clamping) | Purpose & Identifiability Target |
|---|---|---|---|
| **`E0` (Baseline)** | Reference ambient ($T_{\text{ref}}$, e.g. stabilized chuck) | Unloaded / reference zero load | Baseline reference conductance, $V_{th}$, and zero-strain DIC speckle frame |
| **`E1` (Thermal Only)** | Varied across equilibrated chuck steps (within device SOA) | Unloaded ($F = 0$, free thermal expansion) | Isolates pure lattice/phonon temperature dependence $a_1 \theta$ & $V_{th}(T)$ without applied external stress |
| **`E2` (Mechanical Only)** | Held constant at $T_{\text{ref}}$ via closed-loop chuck + short pulsed I-V | Stepped 4PB / uniaxial fixture loads (loading + unloading cycles) | Isolates isothermal mechanical stress coefficient $a_2 s$ + checks loading/unloading hysteresis |
| **`E3` (Cross-Factorial)** | Varied elevated + reference chuck setpoints | Applied controlled 4PB loads at each $T$ | Breaks collinearity between $\theta$ and $s$, exposing interaction $a_3 \theta s$ |
| **`E4` (Repeatability Replicate)** | Repeated baseline $T_{\text{ref}}$ | Repeated unloaded reference | Quantifies wirebond/probe contact drift, creep, and sensor baseline variance |
| **`E5` (Boundary Intervention)** | Reference / elevated | Controlled package clamp / heatsink torque step | Tests whether observed shifts arise from thermal boundary conductance ($h_{\text{eff}}$) vs bulk $\mu(\sigma_h)$ |

---

## 2. Nuisance Variable Controls (Section B2 & B3)

- **Kelvin 4-Wire Contact Isolation:** Use 4-wire Kelvin drain/source sensing and dedicated contact-resistance monitor checks (`E0`, `E4`) so mechanical probe pressure changes cannot impersonate bulk channel mobility shifts.
- **Short-Pulse Electrical Separation (`<= 100 us`):** Pair steady DC sweeps with low-duty pulsed $I_d$–$V_{ds}$ sweeps so self-heating $\Delta T_{\text{self}}$ stays $< 1\,\text{K}$ during isothermal `E2` steps.
- **Thermal Equilibration & Drift Blocking:** Hold $\ge 3\tau_{\text{th}}$ after every chuck setpoint change (`E1`, `E3`) until IR/TC variance drops within sensor noise floor; randomize `(T, F)` block order where fixture allows and record full ascending/descending loading hysteresis loops (`E2`).

---

## 3. Multi-Domain Synchronized Measurements (Sections B4–B6)

| Domain | Required Variables & Sensors | Uncertainty & Spatial/Coordinate Requirements |
|---|---|---|
| **Electrical** | $I_d, V_{ds}, V_{gs}, I_g$, pulsed & static transfer/output curves, $R_{ds(on)}$, $V_{th}$ TSEP | SMU calibration tolerance; separate force vs sense leads recorded in schema |
| **Thermal** | $T_{\text{amb}}$, top die IR thermography + micro-TC / RTD chuck reference + timestamped equilibration log | Emissivity calibration vs $T$ on coated/speckled die; affine registration to `device_um` |
| **Mechanical** | Applied load $F$ (load cell), fixture displacement, full-field 2D surface strain $(\varepsilon_{xx}, \varepsilon_{yy}, \varepsilon_{xy})$ via DIC, specimen thickness/span, wafer crystal orientation (`[0001]` / `4° offcut`) | Load cell + DIC noise covariance propagated through `mechanical_reconstruction.py`; **never substitute applied load or surface strain directly for $\sigma_h$** |

---

## 4. Supervising Lab Prerequisite
Exact mechanical load bounds, dielectric isolation clearance, and pulsed current/voltage ceilings must be signed off by the supervising device test laboratory prior to specimen energizing.
