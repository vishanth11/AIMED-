"""Draft 2020-12 JSON Schema validators for device designs and material properties."""

from __future__ import annotations

from typing import Any
from jsonschema import Draft202012Validator

from ..repositories.catalog_repo import CatalogRepository


def validate_design_schema(catalog: CatalogRepository, design: dict[str, Any]) -> list[str]:
    """Validate core schema fields against device-design.schema.json (ignoring internal DB metadata keys)."""
    schema = catalog.get_schema("device-design.schema.json")
    allowed_keys = set(schema.get("properties", {}).keys())
    trimmed = {k: v for k, v in design.items() if k in allowed_keys}
    validator = Draft202012Validator(schema)
    return [f"{list(err.path)}: {err.message}" for err in validator.iter_errors(trimmed)]


def validate_material_property_schema(catalog: CatalogRepository, record: dict[str, Any]) -> list[str]:
    """Validate a MaterialProperty record against material-property.schema.json."""
    schema = catalog.get_schema("material-property.schema.json")
    validator = Draft202012Validator(schema)
    return [f"{list(err.path)}: {err.message}" for err in validator.iter_errors(record)]
