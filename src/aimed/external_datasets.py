"""Phase 4 Research Tasks A & B: Public experimental SiC MOSFET dataset registry and suitability matrix."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[2]
EXTERNAL_DATA_ROOT = ROOT_DIR / "data" / "external"


PUBLIC_CANDIDATE_DATASETS: list[dict[str, Any]] = [
    {
        "dataset_id": "zenodo_20395811",
        "title": 'Dataset for publication "Test Rig for Investigation of New Generation of 3.3kV SiC MOSFET Based Traction Converters"',
        "authors": [
            "Peroutka, Zdenek",
            "Drabek, Pavel",
            "Molnar, Jan",
            "Jara, Martin",
            "Suchy, Ondrej",
            "Janous, Stepan",
            "Mitsui, Yohei",
            "Morisaki, Shota",
            "Horiguchi, Takeshi",
            "Mukunoki, Yasushige",
            "Peroutka, Ales",
        ],
        "repository": "Zenodo",
        "doi": "10.30420/566541021",
        "record_url": "https://zenodo.org/records/20395811",
        "version": "1.0",
        "license": "CC-BY-4.0",
        "license_verified": True,
        "device_identity": "Mitsubishi Electric FMF750DC-66A 3.3 kV SiC MOSFET half-bridge power module (traction converter)",
        "raw_data_access": "downloaded",
        "access_notes": "Mission_profile_RAW_data.zip (19,063,036 B) and thermocouple figure PNGs downloaded via Zenodo API; Parallel_modules archive (204.5 MB) indexed cleanly.",
        "files_acquired": [
            "data/external/raw/zenodo_20395811/Mission_profile_RAW_data.zip",
            "data/external/raw/zenodo_20395811/Fig_8_thermocouples_wiring.png",
            "data/external/raw/zenodo_20395811/Fig_24_thermocouple_temperatures.png",
        ],
        "suitability": {
            "device_match": "Yes (3.3 kV SiC MOSFET power module)",
            "architecture_match": "Power module (parallel 3-phase traction converter)",
            "material_match": "4H-SiC",
            "electrical_measurements": "Available (1 Hz u_dc, Ia_ef, Ib_ef, Ic_ef, Ua_ef, Ub_ef, Uc_ef, i_chopper)",
            "thermal_measurements": "Available (23 module thermocouples U1T1..W2T4, coolant Tw_AIn/Out, Tw_CIn/Out in degC)",
            "mechanical_measurements": "Absent (no strain, stress, or displacement gauges)",
            "geometry_metadata": "Partial (heatsink & thermocouple wiring figures only; no internal die CAD)",
            "doping_information": "Absent",
            "operating_conditions": "Complete (1504 V DC link, ~41-48 A RMS phase currents, mission profile)",
            "sampling_information": "Complete (1 Hz electrical CSV + ~0.34 s thermal XLSX + MATLAB export script)",
            "measurement_uncertainty": "Absent (sensor tolerance not tabulated)",
            "experimental_provenance": "Verified (University of West Bohemia / Mitsubishi Electric test rig)",
            "licence_status": "Verified (CC-BY-4.0)",
            "raw_data_access_status": "Downloadable (Zenodo open API)",
            "aimed_compatibility": "Subsystem (module thermal + electrical mission profile)",
            "classification": "THERMAL_SUBSYSTEM_VALIDATION",
        },
        "secondary_classification": "MODULE_LEVEL_VALIDATION",
    },
    {
        "dataset_id": "zenodo_7238382",
        "title": "An analytical switching model of SiC MOSFET (with static, capacitive, and experimental DPT XLSX data)",
        "authors": ["Wang, Yaqiang"],
        "repository": "Zenodo",
        "doi": "10.5281/zenodo.7238382",
        "record_url": "https://zenodo.org/records/7238382",
        "version": "1.0",
        "license": "CC-BY-4.0",
        "license_verified": True,
        "device_identity": "1200 V-class ~80 mOhm SiC MOSFET characterization curves + 250 V / 5 A experimental switching transients",
        "raw_data_access": "downloaded",
        "access_notes": "SiC_MOSFET_Model.zip (958,193 B) downloaded via Zenodo API. Contains Rds_on1.xlsx, GateThresholdVoltage1.xlsx, trans1.xlsx (-48.7C to 175C) plus Turn on/off experimental waveforms.",
        "files_acquired": [
            "data/external/raw/zenodo_7238382/SiC_MOSFET_Model.zip",
        ],
        "suitability": {
            "device_match": "Yes (1200 V SiC MOSFET)",
            "architecture_match": "Discrete vertical SiC MOSFET",
            "material_match": "4H-SiC",
            "electrical_measurements": "Available (Rds_on(Tj), Vth(Tj), Id-Vgs at -40/25/175C, Turn-on/off DPT waveforms)",
            "thermal_measurements": "Condition parameter only (Tj in -48.7C to +175C; not dynamic self-heating fields)",
            "mechanical_measurements": "Absent",
            "geometry_metadata": "Absent",
            "doping_information": "Absent",
            "operating_conditions": "Partial (Vgs/Id curves; Vin=250V, Iin=5A in turn_on_120K.m)",
            "sampling_information": "Complete (87 Vth points, 178 Rds points across 3 curves, 86 transfer points per T)",
            "measurement_uncertainty": "Absent",
            "experimental_provenance": "Partially verified (curated static curve spreadsheets + DPT oscilloscope XLSX)",
            "licence_status": "Verified (CC-BY-4.0)",
            "raw_data_access_status": "Downloadable (Zenodo open API)",
            "aimed_compatibility": "Subsystem (electrical conductance G(T) & threshold-shift OOD check)",
            "classification": "ELECTRICAL_SUBSYSTEM_VALIDATION",
        },
        "secondary_classification": "EXTERNAL_GENERALIZATION",
    },
    {
        "dataset_id": "zenodo_24149337",
        "title": "SiC MOSFET switching-loss prediction under manufacturer shift: datasheet dataset, code and per-seed results",
        "authors": ["Oh, Seungchul"],
        "repository": "Zenodo",
        "doi": "10.5281/zenodo.24149337",
        "record_url": "https://zenodo.org/records/24149337",
        "version": "3.3",
        "license": "CC-BY-4.0",
        "license_verified": True,
        "device_identity": "45 commercial SiC MOSFETs (650V/1200V/1700V across 6 manufacturers) + 3300V GeneSiC G3R60MS33N lab DPT",
        "raw_data_access": "downloaded",
        "access_notes": "SiC_MOSFET_SwitchingLoss_Reproducibility_v3.3.zip (2,993,538 B) downloaded via Zenodo API. Includes 283 curated datasheet rows + 27 independent NC State lab DPT rows.",
        "files_acquired": [
            "data/external/raw/zenodo_24149337/SiC_MOSFET_SwitchingLoss_Reproducibility_v3.3.zip",
        ],
        "suitability": {
            "device_match": "Yes (45 commercial SiC MOSFETs + GeneSiC G3R60MS33N JBSFET)",
            "architecture_match": "Planar, trench, and monolithic JBSFET commercial parts",
            "material_match": "4H-SiC",
            "electrical_measurements": "Available (VDD, ID, VGS, Rg, Eon, Eoff, Etot; no continuous I-V channel maps)",
            "thermal_measurements": "Condition parameter only (TJ = 25C to 200C; Lab DPT at 25/75/125C)",
            "mechanical_measurements": "Absent",
            "geometry_metadata": "Absent",
            "doping_information": "Absent",
            "operating_conditions": "Complete (VDD 200-1500V, ID 5-80A, Tj 25-200C, Rg 0-50 Ohm)",
            "sampling_information": "Complete (with data_dictionary.csv and sources_and_provenance.csv)",
            "measurement_uncertainty": "Available (estimated_digitization_uncertainty_pct tabulated per row)",
            "experimental_provenance": "Verified (datasheet URLs + NC State 2021 / IET 2022/2025 citations)",
            "licence_status": "Verified (CC-BY-4.0)",
            "raw_data_access_status": "Downloadable (Zenodo open API)",
            "aimed_compatibility": "External generalization (cross-manufacturer & voltage-class OOD shift)",
            "classification": "EXTERNAL_GENERALIZATION",
        },
        "secondary_classification": "ELECTRICAL_SUBSYSTEM_VALIDATION",
    },
    {
        "dataset_id": "dryad_k98sf7mk9",
        "title": "Data from: Two-phase immersion cooler for medium-voltage silicon carbide MOSFETs",
        "authors": ["Pandey, Hari", "Du, Xinyuan", "Weems, Ethan", "Pierson, Stephen", "Wu, Qiang", "Li, Xiaoling", "Al-Hmoud, Ahmad", "Mantooth, H. Alan", "Hu, Han"],
        "repository": "Dryad",
        "doi": "10.5061/dryad.k98sf7mk9",
        "record_url": "https://datadryad.org/dataset/doi:10.5061/dryad.k98sf7mk9",
        "version": "1.0",
        "license": "CC0-1.0",
        "license_verified": True,
        "device_identity": "6.5 kV SiC MOSFET module under two-phase dielectric immersion cooling",
        "raw_data_access": "blocked_http_401",
        "access_notes": "Dryad API v2 metadata verified (CC0-1.0, ned3-008_ImmersionCooling.zip 109.56 MB + README.md 4.5 KB), but /api/v2/files/.../download and /download return HTTP 401 Unauthorized without authenticated session/browser token.",
        "files_acquired": [],
        "suitability": {
            "device_match": "Yes (6.5 kV SiC MOSFET module)",
            "architecture_match": "Medium-voltage power module",
            "material_match": "4H-SiC",
            "electrical_measurements": "Heat load / power dissipation reported in metadata",
            "thermal_measurements": "Available in archive (thermocouple source/PCB/baseplate + IR video)",
            "mechanical_measurements": "Absent",
            "geometry_metadata": "Package cooler geometry only",
            "doping_information": "Absent",
            "operating_conditions": "Reported in archive README/metadata",
            "sampling_information": "CSV + MATLAB scripts + IR sequences in archive",
            "measurement_uncertainty": "Unconfirmed (archive blocked behind HTTP 401)",
            "experimental_provenance": "Verified (University of Arkansas Power Electronics & Thermal Labs)",
            "licence_status": "Verified (CC0-1.0 via Dryad API)",
            "raw_data_access_status": "Restricted programmatic API (HTTP 401 Unauthorized)",
            "aimed_compatibility": "Subsystem (package cooling & thermal boundary, access-blocked)",
            "classification": "THERMAL_SUBSYSTEM_VALIDATION",
        },
        "secondary_classification": "CONTEXTUAL_REFERENCE_ONLY",
    },
    {
        "dataset_id": "dryad_2rbnzs84t",
        "title": "Data from: Additively manufactured lightweight hybrid multi-tier liquid cooler for 10 kV SiC MOSFET power module",
        "authors": ["Pierson, Stephen", "Wu, Qiang", "Pandey, Hari", "Hu, Han"],
        "repository": "Dryad",
        "doi": "10.5061/dryad.2rbnzs84t",
        "record_url": "https://datadryad.org/dataset/doi:10.5061/dryad.2rbnzs84t",
        "version": "1.0",
        "license": "CC0-1.0",
        "license_verified": True,
        "device_identity": "10 kV SiC MOSFET power module + liquid cooler",
        "raw_data_access": "blocked_http_401",
        "access_notes": "Dryad API v2 metadata verified (CC0-1.0, ned-011_MultiTierColdPlate.zip = 8.60 GB + README.md = 4.2 KB); direct file download returns HTTP 401 Unauthorized and full archive exceeds local lightweight budget.",
        "files_acquired": [],
        "suitability": {
            "device_match": "Yes (10 kV SiC MOSFET module)",
            "architecture_match": "High-voltage power module",
            "material_match": "4H-SiC",
            "electrical_measurements": "Power load metadata only",
            "thermal_measurements": "LabView .lvm + IR .seq in archive",
            "mechanical_measurements": "Absent",
            "geometry_metadata": "Cold-plate CAD (.STEP/.sldprt)",
            "doping_information": "Absent",
            "operating_conditions": "Uninspected (HTTP 401)",
            "sampling_information": "Uninspected (HTTP 401)",
            "measurement_uncertainty": "Absent",
            "experimental_provenance": "Verified (University of Arkansas)",
            "licence_status": "Verified (CC0-1.0 via Dryad API)",
            "raw_data_access_status": "Restricted programmatic API (HTTP 401) + 8.6 GB archive",
            "aimed_compatibility": "Subsystem (liquid cold-plate thermal only)",
            "classification": "THERMAL_SUBSYSTEM_VALIDATION",
        },
        "secondary_classification": "CONTEXTUAL_REFERENCE_ONLY",
    },
    {
        "dataset_id": "strathclyde_87b585f9",
        "title": 'Data for: "Reproducibility and variability in commercial SiC MOSFETs at deep-cryogenic"',
        "authors": ["Powell, Megan", "Rossi, Alessandro", "McGeough, Conor", "Parry, Euan", "Zotov, Alexander"],
        "repository": "University of Strathclyde PurePortal",
        "doi": "10.15129/87b585f9-f7a5-41aa-874b-61b275fcae1e",
        "record_url": "https://pureportal.strath.ac.uk/en/datasets/87b585f9-f7a5-41aa-874b-61b275fcae1e",
        "version": "1.0",
        "license": "CC-BY-4.0",
        "license_verified": True,
        "device_identity": "Commercial SiC MOSFETs measured from room temperature to deep-cryogenic (20 mK)",
        "raw_data_access": "blocked_http_403",
        "access_notes": "DataCite API confirms CC-BY-4.0 and 135 MB archive, but PurePortal host returned HTTP 403 anti-bot challenge to programmatic client; not bypassed per security policy. Furthermore, 20 mK deep-cryogenic freeze-out lies outside AIMED reduced room/power thermal model validity.",
        "files_acquired": [],
        "suitability": {
            "device_match": "Yes (commercial SiC MOSFETs)",
            "architecture_match": "Commercial discrete SiC MOSFETs",
            "material_match": "4H-SiC",
            "electrical_measurements": "Available in portal (I-V sweeps vs T)",
            "thermal_measurements": "Bath temperature setpoint (20 mK to 300 K)",
            "mechanical_measurements": "Absent",
            "geometry_metadata": "Absent",
            "doping_information": "Absent",
            "operating_conditions": "Deep-cryogenic (requires carrier freeze-out & interface-trap physics)",
            "sampling_information": "Unconfirmed (HTTP 403)",
            "measurement_uncertainty": "Unconfirmed (HTTP 403)",
            "experimental_provenance": "Verified (DataCite DOI 10.15129/87b585f9-f7a5-41aa-874b-61b275fcae1e)",
            "licence_status": "Verified (CC-BY-4.0 via DataCite)",
            "raw_data_access_status": "Unavailable programmatically (HTTP 403 anti-bot block)",
            "aimed_compatibility": "Extreme OOD cryogenic electrical variability only (missing freeze-out physics)",
            "classification": "EXTERNAL_GENERALIZATION",
        },
        "secondary_classification": "ELECTRICAL_SUBSYSTEM_VALIDATION",
    },
    {
        "dataset_id": "zenodo_14886776",
        "title": "Multidimensional Characterization of Temperature Sensitive Electrical Parameters in SiC Mosfets using Automation of Measurement Data Analysis",
        "authors": ["Reported Zenodo TSEP abstract authors"],
        "repository": "Zenodo",
        "doi": "10.5281/zenodo.14886776",
        "record_url": "https://zenodo.org/records/14886776",
        "version": "1.0",
        "license": "NOT_CONFIRMED",
        "license_verified": False,
        "device_identity": "Two SiC MOSFET modules (1 new, 1 aged; 15 TSEPs reported in abstract)",
        "raw_data_access": "abstract_only",
        "access_notes": "Zenodo API verified files list contains ONLY Abstract.pdf (12,600 B) with license=None. The referenced 30,000-measurement dataset is NOT hosted in the record (availability=NOT_CONFIRMED).",
        "files_acquired": [],
        "suitability": {
            "device_match": "Reported in abstract (SiC MOSFET modules)",
            "architecture_match": "Power module",
            "material_match": "4H-SiC",
            "electrical_measurements": "Unavailable in archive (abstract PDF only)",
            "thermal_measurements": "Unavailable in archive",
            "mechanical_measurements": "Absent",
            "geometry_metadata": "Absent",
            "doping_information": "Absent",
            "operating_conditions": "Partial",
            "sampling_information": "Unavailable",
            "measurement_uncertainty": "Absent",
            "experimental_provenance": "Abstract only (raw data NOT_CONFIRMED)",
            "licence_status": "Unverified (license=None)",
            "raw_data_access_status": "Unavailable (Abstract.pdf only)",
            "aimed_compatibility": "Incompatible without raw dataset deposit",
            "classification": "UNSUITABLE",
        },
        "secondary_classification": "CONTEXTUAL_REFERENCE_ONLY",
    },
    {
        "dataset_id": "zenodo_15348680",
        "title": 'Dataset for "Stress-induced instabilities of cubic silicon carbide under hydrogen exposure"',
        "authors": ["Indexed Zenodo materials contributors"],
        "repository": "Zenodo",
        "doi": "10.5281/zenodo.15348680",
        "record_url": "https://zenodo.org/records/15348680",
        "version": "1.0",
        "license": "CC-BY-4.0",
        "license_verified": True,
        "device_identity": "Cubic 3C-SiC film material coupon (not a 4H-SiC power MOSFET)",
        "raw_data_access": "metadata_inspected",
        "access_notes": "Inspected via Zenodo API (FIGURE_DATA_SiC.zip, 18.3 KB, CC-BY-4.0). Excluded from device validation because specimen is 3C-SiC hydrogen-exposure film rather than a 4H-SiC MOSFET.",
        "files_acquired": [],
        "suitability": {
            "device_match": "No (3C-SiC coupon, not a MOSFET)",
            "architecture_match": "Thin film material specimen",
            "material_match": "3C-SiC (not 4H-SiC)",
            "electrical_measurements": "Absent",
            "thermal_measurements": "Absent",
            "mechanical_measurements": "Film stress instability data (non-device)",
            "geometry_metadata": "Film only",
            "doping_information": "Absent",
            "operating_conditions": "Material spectroscopy",
            "sampling_information": "Complete",
            "measurement_uncertainty": "Absent",
            "experimental_provenance": "Verified (Zenodo CC-BY-4.0)",
            "licence_status": "Verified (CC-BY-4.0)",
            "raw_data_access_status": "Downloadable",
            "aimed_compatibility": "Contextual material reference only (polytype & architecture mismatch)",
            "classification": "CONTEXTUAL_REFERENCE_ONLY",
        },
        "secondary_classification": "CONTEXTUAL_REFERENCE_ONLY",
    },
]


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_dataset_registry(external_root: Path | None = None) -> dict[str, Any]:
    """Build and persist immutable provenance metadata & suitability registry under data/external/registry/."""
    root = external_root or EXTERNAL_DATA_ROOT
    (root / "registry").mkdir(parents=True, exist_ok=True)
    (root / "metadata").mkdir(parents=True, exist_ok=True)

    now_iso = datetime.now(timezone.utc).isoformat()
    entries: list[dict[str, Any]] = []
    for ds in PUBLIC_CANDIDATE_DATASETS:
        entry = {
            **ds,
            "registered_at": now_iso,
            "raw_checksums": {},
            "raw_sizes_bytes": {},
            "is_real_measured_laboratory_full_multiphysics": False,
        }
        for rel in ds.get("files_acquired", []):
            fp = ROOT_DIR / rel
            if fp.exists():
                entry["raw_sizes_bytes"][fp.name] = fp.stat().st_size
                entry["raw_checksums"][fp.name] = compute_file_sha256(fp)
            else:
                entry["raw_data_access"] = "missing_local_file"
        entries.append(entry)
        meta_path = root / "metadata" / f"{ds['dataset_id']}.json"
        meta_path.write_text(json.dumps(entry, indent=2), encoding="utf-8")

    registry = {
        "registry_version": "4.0.0",
        "generated_at": now_iso,
        "honesty_statement": (
            "Public datasets provide real electrical and thermal subsystem/module measurements; "
            "none provides internal 2D semiconductor stress fields or synchronized electro-thermo-mechanical "
            "stress-mobility verification, so full-device real_data_validated remains False."
        ),
        "counts": {
            "total_cataloged": len(entries),
            "downloaded_raw": sum(1 for e in entries if e["raw_data_access"] == "downloaded"),
            "blocked_or_abstract_only": sum(
                1 for e in entries if e["raw_data_access"] in ("blocked_http_401", "blocked_http_403", "abstract_only")
            ),
        },
        "datasets": entries,
    }
    reg_path = root / "registry" / "dataset_registry.json"
    reg_path.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    return registry
