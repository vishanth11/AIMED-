"""Phase 4 Work Package C: Modular dataset-specific ingestion adapters with explicit unit & quality provenance."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET
import zipfile

from .external_datasets import EXTERNAL_DATA_ROOT, compute_file_sha256


_XLSX_NS = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_xlsx_sheet_rows(path: Path, sheet_index: int = 1) -> list[list[str]]:
    """Read raw cell values from an .xlsx worksheet using stdlib XML + sparse column-letter alignment."""
    target = f"xl/worksheets/sheet{sheet_index}.xml"
    with zipfile.ZipFile(path, "r") as zf:
        if target not in zf.namelist():
            raise FileNotFoundError(f"Worksheet {target} not found in {path}")
        sst: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot.findall("a:si", _XLSX_NS):
                sst.append("".join(t.text or "" for t in si.iter(f"{{{_XLSX_NS['a']}}}t")))
        root = ET.fromstring(zf.read(target))
        rows: list[list[str]] = []
        for row in root.findall(".//a:sheetData/a:row", _XLSX_NS):
            cells: dict[int, str] = {}
            max_idx = -1
            for c in row.findall("a:c", _XLSX_NS):
                ref = c.get("r", "")
                col_letters = "".join(ch for ch in ref if ch.isalpha())
                idx = 0
                for ch in col_letters:
                    idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
                idx = idx - 1 if idx > 0 else max_idx + 1
                max_idx = max(max_idx, idx)
                ctype = c.get("t")
                v_el = c.find("a:v", _XLSX_NS)
                if v_el is None:
                    is_el = c.find("a:is/a:t", _XLSX_NS)
                    val = (is_el.text or "") if is_el is not None else ""
                else:
                    raw = v_el.text or ""
                    if ctype == "s" and raw.isdigit() and int(raw) < len(sst):
                        val = sst[int(raw)]
                    else:
                        val = raw
                cells[idx] = val
            if max_idx >= 0:
                rows.append([cells.get(i, "") for i in range(max_idx + 1)])
        return rows


def convert_unit_audited(value: float, src_unit: str, dst_unit: str, source_column: str) -> tuple[float, dict[str, Any]]:
    """Explicit audited unit conversion retaining original value, unit, and conversion rule."""
    su, du = src_unit.strip(), dst_unit.strip()
    if su == du:
        return float(value), {
            "source_column": source_column,
            "original_value": float(value),
            "original_unit": su,
            "converted_value": float(value),
            "converted_unit": du,
            "conversion_rule": "identity",
        }
    if su == "degC" and du == "K":
        conv = float(value) + 273.15
        rule = "x + 273.15"
    elif su == "mOhm" and du == "Ohm":
        conv = float(value) * 1e-3
        rule = "x * 1e-3"
    elif su == "mA" and du == "A":
        conv = float(value) * 1e-3
        rule = "x * 1e-3"
    elif su == "uJ" and du == "mJ":
        conv = float(value) * 1e-3
        rule = "x * 1e-3"
    elif su == "mJ" and du == "uJ":
        conv = float(value) * 1e3
        rule = "x * 1e3"
    else:
        raise ValueError(f"Unsupported unit conversion: {su!r} -> {du!r} on column {source_column!r}")
    return conv, {
        "source_column": source_column,
        "original_value": float(value),
        "original_unit": su,
        "converted_value": conv,
        "converted_unit": du,
        "conversion_rule": rule,
    }


def _parse_float_strict(raw: Any) -> float | None:
    if raw is None:
        return None
    txt = str(raw).strip()
    if txt == "" or txt.lower() in ("nan", "na", "null", "none"):
        return None
    val = float(txt)
    if not math.isfinite(val):
        return None
    return val


class ExperimentalDatasetAdapter:
    """Base contract for public experimental SiC MOSFET dataset adapters."""

    dataset_id: str = "base"

    def inspect(self, source: Path) -> dict[str, Any]:
        raise NotImplementedError

    def extract_metadata(self, source: Path) -> dict[str, Any]:
        raise NotImplementedError

    def parse(self, source: Path) -> dict[str, Any]:
        raise NotImplementedError

    def map_variables(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def validate(self, mapped_data: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def generate_report(self, dataset: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def run_all(self, source: Path, out_dir: Path | None = None) -> dict[str, Any]:
        info = self.inspect(source)
        meta = self.extract_metadata(source)
        parsed = self.parse(source)
        mapped = self.map_variables(parsed)
        quality = self.validate(mapped)
        bundle = {"inspect": info, "metadata": meta, "mapped": mapped, "quality": quality}
        report = self.generate_report(bundle)
        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{self.dataset_id}_processed.json").write_text(
                json.dumps(bundle, indent=2), encoding="utf-8"
            )
            (out_dir / f"{self.dataset_id}_quality_report.json").write_text(
                json.dumps(report, indent=2), encoding="utf-8"
            )
        return {"bundle": bundle, "report": report}


class Zenodo20395811Adapter(ExperimentalDatasetAdapter):
    """Adapter for 3.3 kV SiC MOSFET Traction Converter Mission Profile (fr06final.csv + fr06final_temperature.xlsx)."""

    dataset_id = "zenodo_20395811"

    def inspect(self, source: Path) -> dict[str, Any]:
        base = source / "Mission profile" if (source / "Mission profile").exists() else source
        files = {p.name: {"size": p.stat().st_size, "sha256": compute_file_sha256(p)} for p in sorted(base.iterdir()) if p.is_file()}
        return {"dataset_id": self.dataset_id, "source_dir": str(base), "files": files}

    def extract_metadata(self, source: Path) -> dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "doi": "10.30420/566541021",
            "zenodo_record": "https://zenodo.org/records/20395811",
            "license": "CC-BY-4.0",
            "device": "Mitsubishi Electric FMF750DC-66A 3.3 kV SiC MOSFET module",
            "variable_mapping": {
                "timestamp": {"source": "Timestamp (CSV) / col A Excel serial (XLSX)", "target": "time_s", "unit": "s"},
                "u_dc": {"source": "0x301:u_dc", "target": "vdc_V", "unit": "V"},
                "phase_currents": {"source": "0x301:Ia_ef, Ib_ef, Ic_ef", "target": "irms_phase_mean_A", "unit": "A"},
                "module_thermocouples": {"source": "U1T1..W2T4 (23 sensors, excl. col Q)", "target": "tc_module_mean_K", "source_unit": "degC", "target_unit": "K"},
                "coolant_inlet": {"source": "0.40 - Tw_A-In, 0.42 - Tw_C-In", "target": "t_coolant_in_K", "source_unit": "degC", "target_unit": "K"},
                "coolant_outlet": {"source": "0.41 - Tw_A-Out, 0.43 - Tw_C-Out", "target": "t_coolant_out_K", "source_unit": "degC", "target_unit": "K"},
            },
        }

    def parse(self, source: Path) -> dict[str, Any]:
        base = source / "Mission profile" if (source / "Mission profile").exists() else source
        with (base / "fr06final.csv").open("r", encoding="utf-8") as fh:
            elec_rows = list(csv.DictReader(fh, delimiter=";"))
        temp_rows = read_xlsx_sheet_rows(base / "fr06final_temperature.xlsx", sheet_index=1)
        return {"elec_rows": elec_rows, "temp_header": temp_rows[0], "temp_rows": temp_rows[1:]}

    def map_variables(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        # Build temperature lookup indexed by seconds-of-day from Excel serial fraction
        temp_samples: list[tuple[float, dict[str, float]]] = []
        rejected: list[dict[str, Any]] = []
        missing_count = 0
        conversion_samples: list[dict[str, Any]] = []

        # Thermocouple indices matching teplota_export.m: cols 1..16 (U/V), 18..24 (W); col 17 is Q; 25..28 Tw coolant
        tc_cols = [i for i in range(1, 25) if i != 17]
        cool_in_cols = [25, 27]
        cool_out_cols = [26, 28]

        for r_idx, row in enumerate(parsed_data["temp_rows"], start=2):
            serial = _parse_float_strict(row[0] if len(row) > 0 else None)
            if serial is None:
                missing_count += 1
                rejected.append({"source": "fr06final_temperature.xlsx", "row": r_idx, "reason": "missing_timestamp"})
                continue
            sec_of_day = (serial % 1.0) * 86400.0
            tcs_c = [_parse_float_strict(row[c]) for c in tc_cols if c < len(row)]
            tcs_valid = [v for v in tcs_c if v is not None]
            cin_valid = [v for v in (_parse_float_strict(row[c]) for c in cool_in_cols if c < len(row)) if v is not None]
            cout_valid = [v for v in (_parse_float_strict(row[c]) for c in cool_out_cols if c < len(row)) if v is not None]
            if not tcs_valid or not cin_valid:
                missing_count += 1
                rejected.append({"source": "fr06final_temperature.xlsx", "row": r_idx, "reason": "missing_tc_or_coolant"})
                continue
            tc_mean_c = sum(tcs_valid) / len(tcs_valid)
            tc_max_c = max(tcs_valid)
            cin_c = sum(cin_valid) / len(cin_valid)
            cout_c = sum(cout_valid) / len(cout_valid) if cout_valid else cin_c
            tc_mean_k, aud_m = convert_unit_audited(tc_mean_c, "degC", "K", "tc_module_mean")
            tc_max_k, _ = convert_unit_audited(tc_max_c, "degC", "K", "tc_module_max")
            cin_k, aud_c = convert_unit_audited(cin_c, "degC", "K", "Tw_In")
            cout_k, _ = convert_unit_audited(cout_c, "degC", "K", "Tw_Out")
            if len(conversion_samples) < 4:
                conversion_samples.extend([aud_m, aud_c])
            temp_samples.append((
                sec_of_day,
                {
                    "tc_mean_K": tc_mean_k,
                    "tc_max_K": tc_max_k,
                    "tc_mean_C": tc_mean_c,
                    "tc_max_C": tc_max_c,
                    "t_coolant_in_K": cin_k,
                    "t_coolant_out_K": cout_k,
                    "n_tc_active": len(tcs_valid),
                },
            ))

        temp_times = [t for t, _ in temp_samples]
        records: list[dict[str, Any]] = []
        t0_sec: float | None = None
        seen_ts: set[str] = set()
        duplicate_rows = 0

        for e_idx, er in enumerate(parsed_data["elec_rows"], start=2):
            ts_str = (er.get("Timestamp") or "").strip()
            if ts_str in seen_ts:
                duplicate_rows += 1
                rejected.append({"source": "fr06final.csv", "row": e_idx, "reason": "duplicate_timestamp", "ts": ts_str})
                continue
            parts = ts_str.split(":")
            if len(parts) != 3:
                rejected.append({"source": "fr06final.csv", "row": e_idx, "reason": "malformed_timestamp"})
                continue
            seen_ts.add(ts_str)
            sec = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
            if t0_sec is None:
                t0_sec = float(sec)
            u_dc = _parse_float_strict(er.get("0x301:u_dc"))
            ia = _parse_float_strict(er.get("0x301:Ia_ef"))
            ib = _parse_float_strict(er.get("0x301:Ib_ef"))
            ic = _parse_float_strict(er.get("0x301:Ic_ef"))
            ich = _parse_float_strict(er.get("0x301:i_chopper"))
            ua = _parse_float_strict(er.get("0x301:Ua_ef"))
            if None in (u_dc, ia, ib, ic):
                missing_count += 1
                rejected.append({"source": "fr06final.csv", "row": e_idx, "reason": "missing_electrical"})
                continue
            # Match nearest thermal timestamp within 2.5 s
            import bisect
            pos = bisect.bisect_left(temp_times, sec)
            cand_i = min(max(pos, 0), len(temp_times) - 1)
            if pos > 0 and abs(temp_times[pos - 1] - sec) < abs(temp_times[cand_i] - sec):
                cand_i = pos - 1
            if abs(temp_times[cand_i] - sec) > 2.5:
                rejected.append({"source": "fr06final.csv", "row": e_idx, "reason": "unmatched_thermal_timestamp"})
                continue
            th = temp_samples[cand_i][1]
            irms_mean = math.sqrt((ia ** 2 + ib ** 2 + ic ** 2) / 3.0)
            records.append({
                "timestamp": ts_str,
                "time_s": float(sec - t0_sec),
                "vdc_V": float(u_dc),
                "ia_rms_A": float(ia),
                "ib_rms_A": float(ib),
                "ic_rms_A": float(ic),
                "irms_mean_A": float(irms_mean),
                "irms_sq_A2": float(irms_mean ** 2),
                "i_chopper_A": float(ich) if ich is not None else 0.0,
                "u_phase_a_V": float(ua) if ua is not None else 0.0,
                **th,
                "delta_T_tc_to_coolant_K": float(th["tc_mean_K"] - th["t_coolant_in_K"]),
                "delta_T_max_to_coolant_K": float(th["tc_max_K"] - th["t_coolant_in_K"]),
            })

        return {
            "dataset_id": self.dataset_id,
            "records": records,
            "conversion_audit": conversion_samples,
            "rejected_rows": rejected,
            "missing_observations": missing_count,
            "duplicate_rows": duplicate_rows,
        }

    def validate(self, mapped_data: dict[str, Any]) -> dict[str, Any]:
        recs = mapped_data["records"]
        times = [r["time_s"] for r in recs]
        monotonic = all(times[i] > times[i - 1] for i in range(1, len(times)))
        temps = [r["tc_mean_K"] for r in recs]
        max_temps = [r["tc_max_K"] for r in recs]
        currents = [r["irms_mean_A"] for r in recs]
        outliers = [r for r in recs if not (250.0 <= r["tc_mean_K"] <= 480.0 and 0.0 <= r["vdc_V"] <= 3500.0)]
        return {
            "n_accepted": len(recs),
            "n_rejected": len(mapped_data["rejected_rows"]),
            "missing_observations": mapped_data["missing_observations"],
            "duplicate_rows": mapped_data["duplicate_rows"],
            "timestamps_monotonic": monotonic,
            "outlier_count": len(outliers),
            "ranges": {
                "time_s": [min(times), max(times)] if times else [],
                "tc_mean_K": [min(temps), max(temps)] if temps else [],
                "tc_max_K": [min(max_temps), max(max_temps)] if max_temps else [],
                "irms_mean_A": [min(currents), max(currents)] if currents else [],
            },
            "valid": len(recs) > 100 and monotonic and len(outliers) == 0,
        }

    def generate_report(self, dataset: dict[str, Any]) -> dict[str, Any]:
        q = dataset["quality"]
        return {
            "dataset_id": self.dataset_id,
            "status": "INGESTED_THERMAL_SUBSYSTEM" if q["valid"] else "QUALITY_WARNING",
            "quality": q,
            "metadata": dataset["metadata"],
            "sample_records": dataset["mapped"]["records"][:5],
        }


class Zenodo7238382Adapter(ExperimentalDatasetAdapter):
    """Adapter for Zenodo 7238382 SiC MOSFET static (Rds_on, Vth, Id-Vgs) & DPT waveform XLSX tables."""

    dataset_id = "zenodo_7238382"

    def inspect(self, source: Path) -> dict[str, Any]:
        files = {p.name: {"size": p.stat().st_size, "sha256": compute_file_sha256(p)} for p in sorted(source.iterdir()) if p.is_file()}
        return {"dataset_id": self.dataset_id, "source_dir": str(source), "files": files}

    def extract_metadata(self, source: Path) -> dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "doi": "10.5281/zenodo.7238382",
            "license": "CC-BY-4.0",
            "device": "1200 V ~80 mOhm SiC MOSFET characterization dataset (Wang Yaqiang)",
            "variable_mapping": {
                "Rds_on1.xlsx": {"Tj": {"source_unit": "degC", "target_unit": "K"}, "Rds_on": {"source_unit": "mOhm", "target_unit": "Ohm"}},
                "GateThresholdVoltage1.xlsx": {"Tj": {"source_unit": "degC", "target_unit": "K"}, "Vth": {"source_unit": "V", "target_unit": "V"}},
                "trans1.xlsx": {"curves": ["-40C", "25C", "175C"], "Vgs": "V", "Id": "A"},
            },
        }

    def parse(self, source: Path) -> dict[str, Any]:
        return {
            "rds_sheet2": read_xlsx_sheet_rows(source / "Rds_on1.xlsx", sheet_index=2),
            "rds_sheet3": read_xlsx_sheet_rows(source / "Rds_on1.xlsx", sheet_index=3),
            "rds_sheet4": read_xlsx_sheet_rows(source / "Rds_on1.xlsx", sheet_index=4),
            "vth_sheet1": read_xlsx_sheet_rows(source / "GateThresholdVoltage1.xlsx", sheet_index=1),
            "trans_sheet1": read_xlsx_sheet_rows(source / "trans1.xlsx", sheet_index=1),
        }

    def map_variables(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        rejected: list[dict[str, Any]] = []
        missing_count = 0
        conv_audit: list[dict[str, Any]] = []

        rds_curves: dict[str, list[dict[str, float]]] = {}
        for cname, key in (("curve_low_rds", "rds_sheet2"), ("curve_mid_rds", "rds_sheet3"), ("curve_high_rds", "rds_sheet4")):
            pts: list[dict[str, float]] = []
            for idx, r in enumerate(parsed_data[key], start=1):
                t_c = _parse_float_strict(r[0] if len(r) > 0 else None)
                rds_m = _parse_float_strict(r[1] if len(r) > 1 else None)
                if t_c is None or rds_m is None:
                    missing_count += 1
                    rejected.append({"source": f"Rds_on1.xlsx:{key}", "row": idx, "reason": "empty_or_nonfinite"})
                    continue
                t_k, a_t = convert_unit_audited(t_c, "degC", "K", "Tj")
                rds_ohm, a_r = convert_unit_audited(rds_m, "mOhm", "Ohm", "Rds_on")
                if len(conv_audit) < 4:
                    conv_audit.extend([a_t, a_r])
                pts.append({"tj_C": t_c, "tj_K": t_k, "rds_on_mOhm": rds_m, "rds_on_Ohm": rds_ohm, "conductance_S": 1.0 / rds_ohm})
            rds_curves[cname] = sorted(pts, key=lambda p: p["tj_K"])

        vth_pts: list[dict[str, float]] = []
        for idx, r in enumerate(parsed_data["vth_sheet1"], start=1):
            t_c = _parse_float_strict(r[0] if len(r) > 0 else None)
            vth = _parse_float_strict(r[1] if len(r) > 1 else None)
            if t_c is None or vth is None:
                missing_count += 1
                continue
            t_k, _ = convert_unit_audited(t_c, "degC", "K", "Tj")
            vth_pts.append({"tj_C": t_c, "tj_K": t_k, "vth_V": vth})
        vth_pts.sort(key=lambda p: p["tj_K"])

        # trans1.xlsx has 3 curves side-by-side: cols (0,1)=-40C, (3,4)=25C, (6,7)=175C
        trans_curves: dict[str, list[dict[str, float]]] = {"-40C": [], "25C": [], "175C": []}
        col_map = [("-40C", -40.0, 0, 1), ("25C", 25.0, 3, 4), ("175C", 175.0, 6, 7)]
        for r in parsed_data["trans_sheet1"][1:]:
            for label, t_c, cx, cy in col_map:
                vx = _parse_float_strict(r[cx] if len(r) > cx else None)
                iy = _parse_float_strict(r[cy] if len(r) > cy else None)
                if vx is not None and iy is not None:
                    trans_curves[label].append({"tj_C": t_c, "tj_K": t_c + 273.15, "vgs_V": vx, "id_A": iy})

        return {
            "dataset_id": self.dataset_id,
            "rds_curves": rds_curves,
            "vth_curve": vth_pts,
            "transfer_curves": trans_curves,
            "conversion_audit": conv_audit,
            "rejected_rows": rejected,
            "missing_observations": missing_count,
        }

    def validate(self, mapped_data: dict[str, Any]) -> dict[str, Any]:
        n_rds = sum(len(v) for v in mapped_data["rds_curves"].values())
        n_vth = len(mapped_data["vth_curve"])
        n_trans = sum(len(v) for v in mapped_data["transfer_curves"].values())
        all_t = [p["tj_K"] for v in mapped_data["rds_curves"].values() for p in v]
        all_r = [p["rds_on_Ohm"] for v in mapped_data["rds_curves"].values() for p in v]
        return {
            "n_rds_points": n_rds,
            "n_vth_points": n_vth,
            "n_transfer_points": n_trans,
            "n_accepted": n_rds + n_vth + n_trans,
            "n_rejected": len(mapped_data["rejected_rows"]),
            "tj_K_range": [min(all_t), max(all_t)] if all_t else [],
            "rds_Ohm_range": [min(all_r), max(all_r)] if all_r else [],
            "valid": n_rds > 100 and n_vth > 50 and n_trans > 100 and all(r > 0 for r in all_r),
        }

    def generate_report(self, dataset: dict[str, Any]) -> dict[str, Any]:
        q = dataset["quality"]
        return {
            "dataset_id": self.dataset_id,
            "status": "INGESTED_ELECTRICAL_SUBSYSTEM" if q["valid"] else "QUALITY_WARNING",
            "quality": q,
            "metadata": dataset["metadata"],
            "sample_rds": dataset["mapped"]["rds_curves"]["curve_low_rds"][:5],
        }


class Zenodo24149337Adapter(ExperimentalDatasetAdapter):
    """Adapter for Zenodo 24149337 (45 commercial SiC MOSFETs across 6 manufacturers + 3.3kV Lab DPT)."""

    dataset_id = "zenodo_24149337"

    def inspect(self, source: Path) -> dict[str, Any]:
        root = source / "SiC_MOSFET_SwitchingLoss_Reproducibility" if (source / "SiC_MOSFET_SwitchingLoss_Reproducibility").exists() else source
        files = {}
        for rel in ("data/all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv", "data/external_3.3kV_DPT/PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv"):
            fp = root / rel
            if fp.exists():
                files[fp.name] = {"size": fp.stat().st_size, "sha256": compute_file_sha256(fp)}
        return {"dataset_id": self.dataset_id, "source_dir": str(root), "files": files}

    def extract_metadata(self, source: Path) -> dict[str, Any]:
        return {
            "dataset_id": self.dataset_id,
            "doi": "10.5281/zenodo.24149337",
            "license": "CC-BY-4.0",
            "device": "45 commercial SiC MOSFETs (650V/1200V/1700V across 6 manufacturers) + G3R60MS33N 3300V Lab DPT",
        }

    def parse(self, source: Path) -> dict[str, Any]:
        root = source / "SiC_MOSFET_SwitchingLoss_Reproducibility" if (source / "SiC_MOSFET_SwitchingLoss_Reproducibility").exists() else source
        with (root / "data/all_45_devices/SiC_SwitchingLoss_45Device_Raw_v3.csv").open("r", encoding="utf-8-sig") as fh:
            rows_45 = list(csv.DictReader(fh))
        with (root / "data/external_3.3kV_DPT/PUBLIC_LAB_DPT_3300V_27_GeneSiC_JBSFET.csv").open("r", encoding="utf-8-sig") as fh:
            rows_dpt = list(csv.DictReader(fh))
        return {"rows_45": rows_45, "rows_dpt": rows_dpt}

    def map_variables(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        accepted_45: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []
        conv_audit: list[dict[str, Any]] = []

        for idx, r in enumerate(parsed_data["rows_45"], start=2):
            if (r.get("training_use") or "").strip().upper() == "NO":
                rejected.append({"source": "SiC_SwitchingLoss_45Device_Raw_v3.csv", "row": idx, "row_id": r.get("row_id"), "reason": r.get("conflict_flag") or "excluded_training_use_NO"})
                continue
            vdd = _parse_float_strict(r.get("VDD_V"))
            id_a = _parse_float_strict(r.get("ID_A"))
            t_c = _parse_float_strict(r.get("temperature_C"))
            etot = _parse_float_strict(r.get("Etot_calc_uJ") or r.get("Etot_reported_uJ"))
            if None in (vdd, id_a, t_c, etot):
                rejected.append({"source": "SiC_SwitchingLoss_45Device_Raw_v3.csv", "row": idx, "reason": "missing_numeric"})
                continue
            t_k, a_t = convert_unit_audited(t_c, "degC", "K", "temperature_C")
            if len(conv_audit) < 2:
                conv_audit.append(a_t)
            accepted_45.append({
                "row_id": r.get("row_id"),
                "manufacturer": r.get("manufacturer"),
                "device": r.get("device"),
                "voltage_class_V": _parse_float_strict(r.get("voltage_class_V")) or vdd,
                "vdd_V": float(vdd),
                "id_A": float(id_a),
                "tj_C": float(t_c),
                "tj_K": t_k,
                "etot_uJ": float(etot),
                "source_quality": r.get("source_quality"),
                "uncert_pct": _parse_float_strict(r.get("estimated_digitization_uncertainty_pct")) or 0.0,
            })

        accepted_dpt: list[dict[str, Any]] = []
        for idx, r in enumerate(parsed_data["rows_dpt"], start=2):
            vdd = _parse_float_strict(r.get("test_VDD_V"))
            id_a = _parse_float_strict(r.get("test_ID_A"))
            t_c = _parse_float_strict(r.get("test_Tj_C"))
            esw = _parse_float_strict(r.get("Esw_uJ"))
            if None in (vdd, id_a, t_c, esw):
                continue
            t_k, _ = convert_unit_audited(t_c, "degC", "K", "test_Tj_C")
            accepted_dpt.append({
                "record_id": r.get("record_id"),
                "manufacturer": r.get("manufacturer"),
                "device": r.get("device_id"),
                "voltage_class_V": 3300.0,
                "vdd_V": float(vdd),
                "id_A": float(id_a),
                "tj_C": float(t_c),
                "tj_K": t_k,
                "etot_uJ": float(esw),
                "evidence": r.get("measurement_evidence"),
            })

        return {
            "dataset_id": self.dataset_id,
            "devices_45": accepted_45,
            "lab_dpt_3300v": accepted_dpt,
            "conversion_audit": conv_audit,
            "rejected_rows": rejected,
        }

    def validate(self, mapped_data: dict[str, Any]) -> dict[str, Any]:
        d45 = mapped_data["devices_45"]
        dpt = mapped_data["lab_dpt_3300v"]
        mfrs = sorted(set(r["manufacturer"] for r in d45))
        return {
            "n_45device_accepted": len(d45),
            "n_lab_dpt_accepted": len(dpt),
            "n_accepted": len(d45) + len(dpt),
            "n_rejected": len(mapped_data["rejected_rows"]),
            "manufacturers": mfrs,
            "voltage_classes_V": sorted(set(r["voltage_class_V"] for r in d45)) + [3300.0],
            "valid": len(d45) >= 250 and len(dpt) == 27,
        }

    def generate_report(self, dataset: dict[str, Any]) -> dict[str, Any]:
        q = dataset["quality"]
        return {
            "dataset_id": self.dataset_id,
            "status": "INGESTED_EXTERNAL_GENERALIZATION" if q["valid"] else "QUALITY_WARNING",
            "quality": q,
            "metadata": dataset["metadata"],
            "sample_records": dataset["mapped"]["devices_45"][:5],
        }


def ingest_all_public_datasets(external_root: Path | None = None) -> dict[str, Any]:
    """Run all implemented adapters across downloaded archives under data/external/extracted/."""
    root = external_root or EXTERNAL_DATA_ROOT
    ext = root / "extracted"
    proc = root / "processed"
    proc.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for cls, sub in (
        (Zenodo20395811Adapter, "zenodo_20395811"),
        (Zenodo7238382Adapter, "zenodo_7238382"),
        (Zenodo24149337Adapter, "zenodo_24149337"),
    ):
        src = ext / sub
        if src.exists():
            outputs[sub] = cls().run_all(src, out_dir=proc)
    return outputs
