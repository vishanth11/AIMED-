"""Modular design-import adapter interfaces and security sanitization utilities."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET


SUPPORTED_FORMATS = {
    "svg", "png", "jpg", "jpeg", "pdf",
    "msh",
    "gds", "gds2", "oas", "oasis", "dxf", "cif", "lef", "def",
    "step", "stp", "iges", "igs",
}


class ImportSecurityError(ValueError):
    """Raised on unsafe filename, path traversal, size limit, or malformed payload."""


def sanitize_filename(raw_name: str) -> str:
    if not raw_name or "\x00" in raw_name:
        raise ImportSecurityError("Invalid empty or null-byte filename.")
    if "/" in raw_name or "\\" in raw_name or ".." in raw_name:
        raise ImportSecurityError("Path traversal characters are not allowed in filename.")
    base = Path(raw_name).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not cleaned or cleaned.startswith("."):
        raise ImportSecurityError("Invalid sanitized filename.")
    return cleaned


def sanitize_svg_content(svg_text: str) -> str:
    """Strip executable scripts, event handlers, javascript: URIs, and foreignObject tags from SVG."""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        raise ImportSecurityError(f"Malformed SVG XML: {exc}") from exc

    tag_name = root.tag.split("}")[-1].lower()
    if tag_name != "svg":
        raise ImportSecurityError("Uploaded SVG file does not have <svg> root element.")

    blocked_tags = {"script", "foreignobject", "iframe", "object", "embed"}
    for parent in list(root.iter()):
        for child in list(parent):
            local = child.tag.split("}")[-1].lower()
            if local in blocked_tags:
                parent.remove(child)
        for attr_k in list(parent.attrib.keys()):
            lk = attr_k.lower()
            val = parent.attrib[attr_k].strip().lower()
            if lk.startswith("on") or val.startswith("javascript:"):
                del parent.attrib[attr_k]

    return ET.tostring(root, encoding="unicode")


class DesignImportAdapter(ABC):
    """Modular adapter contract for CAD, chip layout, mesh, and reference formats."""

    name: str = "base"

    @abstractmethod
    def detect_format(self, file_path: Path) -> str:
        ...

    @abstractmethod
    def inspect(self, file_path: Path) -> dict[str, Any]:
        ...

    @abstractmethod
    def parse(self, file_path: Path) -> dict[str, Any]:
        ...

    @abstractmethod
    def extract_geometry(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        ...

    @abstractmethod
    def validate(self, parsed_data: dict[str, Any]) -> dict[str, Any]:
        ...
