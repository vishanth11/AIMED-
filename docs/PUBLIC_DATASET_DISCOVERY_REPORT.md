# AIMED Phase 4 — Public Experimental Dataset Discovery & Suitability Report (`PUBLIC_DATASET_DISCOVERY_REPORT.md`)

**Generated:** 2026-12-20
**Registry Artifact:** [dataset_registry.json](file:///e:/PROJECTS/semiconductor_coupling_phase2/data/external/registry/dataset_registry.json)
**Discovery Module:** `src/aimed/external_datasets.py`

---

## 1. Repository Investigation Summary

AIMED investigated Zenodo, Dryad, DataCite, University of Strathclyde PurePortal, Figshare, and Harvard Dataverse to identify real, openly licensed Silicon Carbide (SiC) MOSFET datasets compatible with AIMED's physical domains.

- **Cataloged Candidates:** `8` public datasets (`7` SiC MOSFET / module electrical or thermal records + `1` 3C-SiC film stress exclusion)
- **Downloaded & SHA-256 Verified Locally (`3`):** `zenodo_20395811`, `zenodo_7238382`, `zenodo_24149337`
- **Honest Access / Deposit Restrictions Logged (`4`):** `dryad_k98sf7mk9` (HTTP `401`), `dryad_2rbnzs84t` (HTTP `401` + `8.60 GB`), `strathclyde_87b585f9` (HTTP `403` anti-bot challenge; not bypassed), `zenodo_14886776` (`Abstract.pdf` only; `NOT_CONFIRMED`)
- **Polytype / Domain Exclusion (`1`):** `zenodo_15348680` (`3C-SiC` hydrogen-exposure film, not a `4H-SiC` MOSFET)

---

## 2. Formal Dataset Suitability Matrix

| Dataset ID | Device & Material | Electrical | Thermal | Mechanical | Provenance & Licence | Raw Data Access | Suitability Classification |
|---|---|---|---|---|---|---|---|
| **`zenodo_20395811`** | 3.3 kV Mitsubishi `FMF750DC-66A` SiC module (`4H-SiC`) | `1 Hz` $u_{dc}$, $I_{a,b,c,\text{ef}}$, $U_{a,b,c,\text{ef}}$ | 23 module TCs + water `Tw_In/Out` (`25.4–50.5°C`) | Absent | Verified (`DOI: 10.30420/566541021`, `CC-BY-4.0`) | **Downloaded** (`19.06 MB`) | **`THERMAL_SUBSYSTEM_VALIDATION`** (`MODULE_LEVEL_VALIDATION`) |
| **`zenodo_7238382`** | 1200 V ~80 mΩ SiC MOSFET (`4H-SiC`) | $R_{ds(on)}(T_j)$, $V_{th}(T_j)$, $I_d(V_{gs})$, DPT waveforms | Condition $T_j \in [-48.7, 175]^\circ\text{C}$ | Absent | Partially verified (`DOI: 10.5281/zenodo.7238382`, `CC-BY-4.0`) | **Downloaded** (`958 KB`) | **`ELECTRICAL_SUBSYSTEM_VALIDATION`** (`EXTERNAL_GENERALIZATION`) |
| **`zenodo_24149337`** | 45 commercial SiC MOSFETs (6 mfrs, 650–1700 V) + 3.3 kV `G3R60MS33N` Lab DPT | Datasheet + Lab DPT $V_{DD}, I_D, R_g, E_{on}, E_{off}$ | Condition $T_j \in [25, 200]^\circ\text{C}$ | Absent | Verified (`DOI: 10.5281/zenodo.24149337`, `CC-BY-4.0`) | **Downloaded** (`2.99 MB`) | **`EXTERNAL_GENERALIZATION`** (`ELECTRICAL_SUBSYSTEM_VALIDATION`) |
| **`dryad_k98sf7mk9`** | 6.5 kV SiC module immersion cooler (`4H-SiC`) | Heat-load metadata | Source/PCB/baseplate TC + IR reported | Absent | Verified (`CC0-1.0` via Dryad API) | **Blocked (`HTTP 401`)** (`109.6 MB`) | `THERMAL_SUBSYSTEM_VALIDATION` (metadata only) |
| **`dryad_2rbnzs84t`** | 10 kV SiC liquid cold-plate (`4H-SiC`) | Power metadata | `.lvm` + IR `.seq` reported | Absent | Verified (`CC0-1.0` via Dryad API) | **Blocked (`HTTP 401`)** (`8.60 GB`) | `THERMAL_SUBSYSTEM_VALIDATION` (metadata only) |
| **`strathclyde_87b585f9`** | Commercial SiC MOSFETs deep-cryogenic (`4H-SiC`) | I-V sweeps reported | Bath `20 mK – 300 K` | Absent | Verified (`DOI: 10.15129/...`, `CC-BY-4.0`) | **Blocked (`HTTP 403`)** (`135 MB`) | `EXTERNAL_GENERALIZATION` (cryogenic freeze-out outside reduced solver) |
| **`zenodo_14886776`** | Two SiC modules (TSEP abstract) | Unavailable (`Abstract.pdf` only) | Unavailable | Absent | Unverified (`license=None`, `NOT_CONFIRMED`) | **Abstract only** (`12.6 KB`) | **`UNSUITABLE`** |
| **`zenodo_15348680`** | Cubic `3C-SiC` film coupon | Absent | Absent | Film stress (non-device) | Verified (`CC-BY-4.0`) | Metadata inspected (`18.3 KB`) | **`CONTEXTUAL_REFERENCE_ONLY`** |

---

## 3. Critical Gap Finding

Zero discovered public SiC MOSFET datasets provide synchronized electrical sweeps paired with internal 2D temperature fields and calibrated mechanical stress/strain measurements ($\sigma_h$). Therefore, public datasets validate **electrical and thermal subsystems and OOD generalization**, while full-device electro-thermo-mechanical `real_data_validated` remains **`False`**.
