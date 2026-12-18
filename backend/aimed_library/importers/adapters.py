"""Concrete import adapters for reference images, Gmsh ASCII meshes, and honest unavailable CAD/EDA formats."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import struct
from typing import Any
import xml.etree.ElementTree as ET

from .base import DesignImportAdapter, ImportSecurityError, sanitize_svg_content


class SvgReferenceAdapter(DesignImportAdapter):
    """Sanitized SVG reference-only adapter (never marks schematic SVG as physically validated)."""

    name = "svg_reference_adapter"

    def detect_format(self, file_path: Path) -> str:
        return "svg"

    def inspect(self, file_path: Path) -> dict[str, Any]:
        text = file_path.read_text(encoding="utf-8", errors="strict")
        clean = sanitize_svg_content(text)
        file_path.write_text(clean, encoding="utf-8")
        return {"format": "svg", "reference_only": True, "sanitized": True, "size_bytes": len(clean.encode("utf-8"))}

    def parse(self, file_path: Path) -> dict[str, Any]:
        text = sanitize_svg_content(file_path.read_text(encoding="utf-8"))
        root = ET.fromstring(text)
        rects = []
        for idx, elem in enumerate(root.iter()):
            if elem.tag.split("}")[-1].lower() == "rect":
                try:
                    rects.append({
                        "shape_id": elem.attrib.get("id", f"svg-rect-{idx}"),
                        "kind": "rect",
                        "x": float(elem.attrib.get("x", 0)),
                        "y": float(elem.attrib.get("y", 0)),
                        "width": float(elem.attrib.get("width", 10)),
                        "height": float(elem.attrib.get("height", 10)),
                    })
                except ValueError:
                    continue
        return {"format": "svg", "reference_only": True, "shapes": rects, "viewBox": root.attrib.get("viewBox")}

    def extract_geometry(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "coordinate_space": {"width": 1000, "height": 700, "unit": "normalized_coordinate", "origin": "top_left"},
            "physical_scale_defined": False,
            "shapes": parsed_data.get("shapes", []),
            "terminal_anchors": [],
            "editable": True,
            "notes": ["Reference SVG import only; not validated physical geometry."],
        }

    def validate(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "valid": True,
            "reference_only": True,
            "warnings": ["SVG is a schematic reference image only; supply physical scale, materials, doping, and BCs before simulation."],
        }


class RasterPdfReferenceAdapter(DesignImportAdapter):
    """Reference-only PNG/JPEG/PDF inspection adapter."""

    name = "raster_pdf_reference_adapter"

    def detect_format(self, file_path: Path) -> str:
        return file_path.suffix.lstrip(".").lower()

    def inspect(self, file_path: Path) -> dict[str, Any]:
        raw = file_path.read_bytes()
        ext = self.detect_format(file_path)
        if ext == "png" and not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ImportSecurityError("Invalid PNG magic header.")
        if ext in ("jpg", "jpeg") and not raw.startswith(b"\xff\xd8"):
            raise ImportSecurityError("Invalid JPEG magic header.")
        if ext == "pdf" and not raw.startswith(b"%PDF-"):
            raise ImportSecurityError("Invalid PDF magic header.")
        return {"format": ext, "reference_only": True, "size_bytes": len(raw)}

    def parse(self, file_path: Path) -> dict[str, Any]:
        info = self.inspect(file_path)
        raw = file_path.read_bytes()
        if info["format"] == "png" and len(raw) >= 24:
            w, h = struct.unpack(">II", raw[16:24])
            info["pixel_dimensions"] = {"width": w, "height": h}
        return info

    def extract_geometry(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "coordinate_space": {"width": 1000, "height": 700, "unit": "normalized_coordinate", "origin": "top_left"},
            "physical_scale_defined": False,
            "shapes": [],
            "terminal_anchors": [],
            "editable": True,
            "notes": ["Raster/PDF reference image only; manual vectorization required."],
        }

    def validate(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "valid": True,
            "reference_only": True,
            "warnings": ["Raster/PDF files are reference-only and cannot be converted directly into validated simulation geometry."],
        }


class GmshMshAdapter(DesignImportAdapter):
    """Gmsh ASCII .msh v2/v4 parser (falls back honestly to adapter_unavailable for binary meshes)."""

    name = "gmsh_msh_adapter"

    def detect_format(self, file_path: Path) -> str:
        return "msh"

    def inspect(self, file_path: Path) -> dict[str, Any]:
        text = file_path.read_text(encoding="utf-8", errors="replace")
        if "$MeshFormat" not in text:
            raise ImportSecurityError("Malformed .msh file: missing $MeshFormat section.")
        return {"format": "msh", "size_bytes": file_path.stat().st_size}

    def parse(self, file_path: Path) -> dict[str, Any]:
        lines = file_path.read_text(encoding="utf-8", errors="replace").splitlines()
        if "$MeshFormat" not in lines:
            raise ImportSecurityError("Malformed .msh file: missing $MeshFormat.")
        fmt_idx = lines.index("$MeshFormat") + 1
        fmt_parts = lines[fmt_idx].split() if fmt_idx < len(lines) else []
        if len(fmt_parts) >= 2 and fmt_parts[1] != "0":
            return {"format": "msh", "status": "adapter_unavailable", "reason": "Binary Gmsh .msh requires gmsh/meshio package (not installed)."}

        n_nodes = 0
        n_elems = 0
        if "$Nodes" in lines:
            ni = lines.index("$Nodes") + 1
            if ni < len(lines):
                parts = lines[ni].split()
                n_nodes = int(parts[0]) if len(parts) == 1 else int(parts[1])
        if "$Elements" in lines:
            ei = lines.index("$Elements") + 1
            if ei < len(lines):
                parts = lines[ei].split()
                n_elems = int(parts[0]) if len(parts) == 1 else int(parts[1])
        return {"format": "msh", "status": "parsed", "mesh_format_version": fmt_parts[0] if fmt_parts else "unknown", "num_nodes": n_nodes, "num_elements": n_elems}

    def extract_geometry(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "coordinate_space": {"width": 1000, "height": 700, "unit": "normalized_coordinate", "origin": "top_left"},
            "physical_scale_defined": False,
            "shapes": [],
            "terminal_anchors": [],
            "editable": True,
            "notes": [f"Imported Gmsh mesh metadata: nodes={parsed_data.get('num_nodes', 0)}, elements={parsed_data.get('num_elements', 0)}."],
        }

    def validate(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        if parsed_data.get("status") == "adapter_unavailable":
            return {"valid": False, "status": "adapter_unavailable", "warnings": [parsed_data["reason"]]}
        ok = parsed_data.get("num_nodes", 0) > 0 and parsed_data.get("num_elements", 0) > 0
        return {
            "valid": ok,
            "warnings": [] if ok else ["Parsed .msh file contains zero nodes or elements."],
        }


class LayoutCadUnavailableAdapter(DesignImportAdapter):
    """Explicit adapter for GDSII/OASIS/DXF/CIF/LEF/DEF/STEP/IGES when external libraries are absent."""

    name = "layout_cad_adapter"

    PKG_REQUIREMENTS = {
        "gds": "klayout or gdstk",
        "gds2": "klayout or gdstk",
        "oas": "klayout or gdstk",
        "oasis": "klayout or gdstk",
        "dxf": "klayout or ezdxf",
        "cif": "klayout",
        "lef": "klayout",
        "def": "klayout",
        "step": "gmsh (OpenCASCADE) or OCP",
        "stp": "gmsh (OpenCASCADE) or OCP",
        "iges": "gmsh (OpenCASCADE) or OCP",
        "igs": "gmsh (OpenCASCADE) or OCP",
    }

    def detect_format(self, file_path: Path) -> str:
        return file_path.suffix.lstrip(".").lower()

    def _check_dependency(self, fmt: str) -> str | None:
        for mod in ("klayout", "gdstk", "ezdxf", "gmsh", "OCP"):
            if importlib.util.find_spec(mod) is not None:
                return mod
        return None

    def inspect(self, file_path: Path) -> dict[str, Any]:
        fmt = self.detect_format(file_path)
        pkg = self._check_dependency(fmt)
        return {
            "format": fmt,
            "size_bytes": file_path.stat().st_size,
            "external_parser_available": pkg is not None,
            "required_external_package": self.PKG_REQUIREMENTS.get(fmt, "external CAD/EDA adapter"),
        }

    def parse(self, file_path: Path) -> dict[str, Any]:
        info = self.inspect(file_path)
        if not info["external_parser_available"]:
            return {
                **info,
                "status": "adapter_unavailable",
                "reason": (
                    f"Parser for '.{info['format']}' is unavailable in the current environment "
                    f"(requires {info['required_external_package']}). Layout/CAD import was not faked."
                ),
            }
        return {**info, "status": "parsed"}

    def extract_geometry(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "coordinate_space": {"width": 1000, "height": 700, "unit": "normalized_coordinate", "origin": "top_left"},
            "physical_scale_defined": False,
            "shapes": [],
            "terminal_anchors": [],
            "editable": True,
            "notes": [parsed_data.get("reason", "Layout/CAD requires explicit process stack, doping, and material mapping.")],
        }

    def validate(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        return {
            "valid": False,
            "status": "adapter_unavailable",
            "warnings": [parsed_data.get("reason", "Adapter unavailable.")],
        }


def get_adapter_for_extension(ext: str) -> DesignImportAdapter:
    e = ext.lstrip(".").lower()
    if e == "svg":
        return SvgReferenceAdapter()
    if e in ("png", "jpg", "jpeg", "pdf"):
        return RasterPdfReferenceAdapter()
    if e == "msh":
        return GmshMshAdapter()
    if e in LayoutCadUnavailableAdapter.PKG_REQUIREMENTS:
        return LayoutCadUnavailableAdapter()
    raise ImportSecurityError(f"Unsupported import file format: '.{e}'")
