"""Bill of Materials (BOM) Generator for CircuitForge Pro.

Generates BOM reports from circuit component data in CSV and JSON formats,
with support for grouping by value, designator mapping, and package info.

Reference: CircuitForge Pro SRD - PCB Integration Module
"""

from __future__ import annotations

import csv
import io
import json
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Optional


# Default package mapping by component prefix
DEFAULT_PACKAGE_MAP: dict[str, str] = {
    "r": "0805",
    "c": "0805",
    "l": "0805",
    "d": "SOD-123",
    "q": "SOT-23",
    "m": "SOT-23",
    "j": "SOT-23",
    "v": "N/A",
    "i": "N/A",
}


@dataclass
class BOMEntry:
    """A single BOM line item (may represent multiple identical components)."""
    designators: list[str] = field(default_factory=list)
    component_name: str = ""
    value: str = ""
    package: str = ""
    quantity: int = 0
    description: str = ""


class BOMGenerator:
    """Generates Bill of Materials from circuit component data.

    Components are provided as a list of dicts with keys:
        - name (str): designator, e.g. "R1"
        - value (str or float): component value, e.g. "1k" or 1000.0
        - prefix (str): component type letter, e.g. "r"
        - package (str, optional): package/footprint name
        - description (str, optional): component description

    Usage:
        gen = BOMGenerator(components)
        csv_text = gen.generate_csv()
        json_text = gen.generate_json()
    """

    def __init__(
        self,
        components: list[dict[str, Any]],
        package_map: Optional[dict[str, str]] = None,
    ) -> None:
        self._components = components
        self._package_map = package_map or DEFAULT_PACKAGE_MAP
        self._entries: list[BOMEntry] = []
        self._build_entries()

    # ------------------------------------------------------------------
    # Internal: build BOM entries grouped by value
    # ------------------------------------------------------------------

    def _component_type_name(self, prefix: str) -> str:
        """Convert a prefix letter to a human-readable type name."""
        type_names: dict[str, str] = {
            "r": "Resistor",
            "c": "Capacitor",
            "l": "Inductor",
            "d": "Diode",
            "q": "BJT",
            "m": "MOSFET",
            "j": "JFET",
            "v": "Voltage Source",
            "i": "Current Source",
            "x": "Subcircuit",
        }
        return type_names.get(prefix.lower(), prefix.upper())

    def _group_key(self, comp: dict[str, Any]) -> str:
        """Create a grouping key from component prefix and value."""
        prefix = comp.get("prefix", comp["name"][0].lower())
        value = str(comp.get("value", ""))
        package = comp.get("package", self._package_map.get(prefix, ""))
        return f"{prefix}|{value}|{package}"

    def _build_entries(self) -> None:
        """Group components by value and build BOM entries."""
        groups: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()

        for comp in self._components:
            key = self._group_key(comp)
            if key not in groups:
                groups[key] = []
            groups[key].append(comp)

        self._entries = []
        for _key, group in groups.items():
            first = group[0]
            prefix = first.get("prefix", first["name"][0].lower())
            designators = sorted([c["name"] for c in group])

            entry = BOMEntry(
                designators=designators,
                component_name=self._component_type_name(prefix),
                value=str(first.get("value", "")),
                package=first.get("package", self._package_map.get(prefix, "")),
                quantity=len(group),
                description=first.get("description", ""),
            )
            self._entries.append(entry)

    # ------------------------------------------------------------------
    # Public: accessors
    # ------------------------------------------------------------------

    @property
    def entries(self) -> list[BOMEntry]:
        """Return the list of BOM entries."""
        return list(self._entries)

    # ------------------------------------------------------------------
    # Public: CSV output
    # ------------------------------------------------------------------

    def generate_csv(self) -> str:
        """Generate a CSV BOM string.

        Columns: Component, Value, Package, Quantity, Designators

        Returns:
            CSV-formatted string.
        """
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Component", "Value", "Package", "Quantity", "Designators"])

        for entry in self._entries:
            writer.writerow([
                entry.component_name,
                entry.value,
                entry.package,
                entry.quantity,
                ", ".join(entry.designators),
            ])

        return output.getvalue()

    # ------------------------------------------------------------------
    # Public: JSON output
    # ------------------------------------------------------------------

    def generate_json(self, indent: int = 2) -> str:
        """Generate a JSON BOM string.

        Returns:
            JSON-formatted string with a list of BOM entry objects.
        """
        data: list[dict[str, Any]] = []
        for entry in self._entries:
            data.append({
                "component": entry.component_name,
                "value": entry.value,
                "package": entry.package,
                "quantity": entry.quantity,
                "designators": entry.designators,
            })

        return json.dumps({"bom": data}, indent=indent)
