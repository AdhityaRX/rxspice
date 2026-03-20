"""Tests for the PCB Integration module.

Tests cover: BOM generation, KiCad netlist export, and LVS checking.
"""

import csv
import io
import json
import sys
import os

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from pcb_integration.kicad_export import KiCadExporter, KICAD_SYMBOL_MAP
from pcb_integration.bom_generator import BOMGenerator
from pcb_integration.lvs_checker import LVSChecker, Netlist


# ============================================================
# Shared test fixtures
# ============================================================

def _simple_rc_components():
    """Return a simple RC circuit component list for testing."""
    return [
        {"name": "R1", "prefix": "r", "value": "1k", "nodes": ["in", "out"]},
        {"name": "C1", "prefix": "c", "value": "100n", "nodes": ["out", "0"]},
        {"name": "V1", "prefix": "v", "value": "5", "nodes": ["in", "0"]},
    ]


def _resistor_network_components():
    """Return components with multiple resistors sharing values."""
    return [
        {"name": "R1", "prefix": "r", "value": "10k", "nodes": ["a", "b"]},
        {"name": "R2", "prefix": "r", "value": "10k", "nodes": ["b", "c"]},
        {"name": "R3", "prefix": "r", "value": "10k", "nodes": ["c", "d"]},
        {"name": "R4", "prefix": "r", "value": "4.7k", "nodes": ["d", "0"]},
        {"name": "C1", "prefix": "c", "value": "100n", "nodes": ["a", "0"]},
        {"name": "C2", "prefix": "c", "value": "100n", "nodes": ["d", "0"]},
    ]


# ============================================================
# BOM Generation Tests
# ============================================================

class TestBOMGeneration:

    def test_bom_simple_circuit(self):
        """BOM for simple RC circuit has correct entries."""
        components = _simple_rc_components()
        gen = BOMGenerator(components)
        entries = gen.entries

        # Should have 3 unique groups (R1, C1, V1 all different)
        assert len(entries) == 3

        # Check that all designators are present
        all_designators = []
        for entry in entries:
            all_designators.extend(entry.designators)
        assert sorted(all_designators) == ["C1", "R1", "V1"]

        # Each entry should have quantity 1
        for entry in entries:
            assert entry.quantity == 1

    def test_bom_grouping_by_value(self):
        """Components with same prefix and value should be grouped."""
        components = _resistor_network_components()
        gen = BOMGenerator(components)
        entries = gen.entries

        # R1, R2, R3 are all 10k -> grouped as one entry with quantity 3
        # R4 is 4.7k -> separate entry
        # C1, C2 are both 100n -> grouped as one entry with quantity 2
        assert len(entries) == 3

        # Find the 10k resistor group
        r10k = [e for e in entries if e.value == "10k"]
        assert len(r10k) == 1
        assert r10k[0].quantity == 3
        assert sorted(r10k[0].designators) == ["R1", "R2", "R3"]

        # Find the 100n capacitor group
        c100n = [e for e in entries if e.value == "100n"]
        assert len(c100n) == 1
        assert c100n[0].quantity == 2
        assert sorted(c100n[0].designators) == ["C1", "C2"]

    def test_csv_output_format(self):
        """CSV output has correct headers and content."""
        components = _simple_rc_components()
        gen = BOMGenerator(components)
        csv_text = gen.generate_csv()

        reader = csv.reader(io.StringIO(csv_text))
        rows = list(reader)

        # Header row
        assert rows[0] == ["Component", "Value", "Package", "Quantity", "Designators"]

        # Should have header + 3 data rows
        assert len(rows) == 4

        # Check that each data row has 5 columns
        for row in rows[1:]:
            assert len(row) == 5

        # Check that quantity column contains valid integers
        for row in rows[1:]:
            assert int(row[3]) >= 1

    def test_json_output_format(self):
        """JSON output has correct structure."""
        components = _simple_rc_components()
        gen = BOMGenerator(components)
        json_text = gen.generate_json()

        data = json.loads(json_text)
        assert "bom" in data
        assert isinstance(data["bom"], list)
        assert len(data["bom"]) == 3

        # Each entry should have the required keys
        required_keys = {"component", "value", "package", "quantity", "designators"}
        for entry in data["bom"]:
            assert required_keys.issubset(set(entry.keys()))
            assert isinstance(entry["designators"], list)
            assert isinstance(entry["quantity"], int)


# ============================================================
# KiCad Export Tests
# ============================================================

class TestKiCadExport:

    def test_kicad_netlist_generation(self):
        """KiCad netlist XML is well-formed and contains all components."""
        components = _simple_rc_components()
        exporter = KiCadExporter(components)
        netlist = exporter.generate_kicad_netlist()

        # Should be valid XML-like structure
        assert netlist.startswith('<?xml version="1.0"')
        assert "<export" in netlist
        assert "</export>" in netlist

        # Should contain all component refs
        assert 'ref="R1"' in netlist
        assert 'ref="C1"' in netlist
        assert 'ref="V1"' in netlist

        # Should contain components and nets sections
        assert "<components>" in netlist
        assert "</components>" in netlist
        assert "<nets>" in netlist
        assert "</nets>" in netlist

        # Should contain net names from the circuit
        assert 'name="in"' in netlist or 'name="0"' in netlist
        assert 'name="out"' in netlist

    def test_kicad_symbol_mapping(self):
        """CircuitForge prefixes map to correct KiCad symbols."""
        assert KiCadExporter.map_symbol("r") == "Device:R"
        assert KiCadExporter.map_symbol("c") == "Device:C"
        assert KiCadExporter.map_symbol("l") == "Device:L"
        assert KiCadExporter.map_symbol("d") == "Diode:D"
        assert KiCadExporter.map_symbol("q") == "Transistor_BJT:BC547"
        assert KiCadExporter.map_symbol("m") == "Transistor_FET:BSS138"

        # Unknown prefix falls back to Device:<PREFIX>
        assert KiCadExporter.map_symbol("z") == "Device:Z"

    def test_kicad_schematic_generation(self):
        """KiCad schematic output contains valid S-expression structure."""
        components = _simple_rc_components()
        exporter = KiCadExporter(components)
        schematic = exporter.generate_kicad_schematic()

        assert "(kicad_sch" in schematic
        assert "(paper \"A4\")" in schematic
        assert "(lib_symbols" in schematic
        assert "\"Reference\"" in schematic
        assert "\"Value\"" in schematic


# ============================================================
# LVS Checker Tests
# ============================================================

class TestLVSChecker:

    def test_identical_netlists_pass(self):
        """Identical netlists should produce a passing LVS report."""
        components = _simple_rc_components()
        netlist1 = Netlist.from_component_list(components)
        netlist2 = Netlist.from_component_list(components)

        checker = LVSChecker()
        report = checker.compare(netlist1, netlist2)

        assert report.passed is True
        assert len(report.missing_components) == 0
        assert len(report.extra_components) == 0
        assert len(report.mismatched_connections) == 0
        assert "PASSED" in report.summary

    def test_missing_component_detected(self):
        """A component missing from netlist2 should be reported."""
        components1 = _simple_rc_components()
        # Remove C1 from netlist2
        components2 = [c for c in _simple_rc_components() if c["name"] != "C1"]

        netlist1 = Netlist.from_component_list(components1)
        netlist2 = Netlist.from_component_list(components2)

        checker = LVSChecker()
        report = checker.compare(netlist1, netlist2)

        assert report.passed is False
        assert "C1" in report.missing_components
        assert "FAILED" in report.summary

    def test_extra_component_detected(self):
        """An extra component in netlist2 should be reported."""
        components1 = _simple_rc_components()
        components2 = _simple_rc_components() + [
            {"name": "R2", "prefix": "r", "value": "2k", "nodes": ["out", "0"]},
        ]

        netlist1 = Netlist.from_component_list(components1)
        netlist2 = Netlist.from_component_list(components2)

        checker = LVSChecker()
        report = checker.compare(netlist1, netlist2)

        assert report.passed is False
        assert "R2" in report.extra_components

    def test_mismatched_connections_detected(self):
        """Mismatched node connections should be reported."""
        components1 = [
            {"name": "R1", "prefix": "r", "value": "1k", "nodes": ["in", "out"]},
        ]
        components2 = [
            {"name": "R1", "prefix": "r", "value": "1k", "nodes": ["in", "gnd"]},
        ]

        netlist1 = Netlist.from_component_list(components1)
        netlist2 = Netlist.from_component_list(components2)

        checker = LVSChecker()
        report = checker.compare(netlist1, netlist2)

        assert report.passed is False
        assert len(report.mismatched_connections) == 1
        assert report.mismatched_connections[0]["component"] == "R1"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
