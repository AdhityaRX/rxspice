"""Layout vs Schematic (LVS) Checker for CircuitForge Pro.

Compares two netlists (typically one from schematic capture and one extracted
from a PCB layout) and reports discrepancies: missing components, extra
components, and mismatched connections.

Reference: CircuitForge Pro SRD - PCB Integration Module
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class LVSReport:
    """Results of an LVS comparison.

    Attributes:
        passed: True if the two netlists match exactly.
        missing_components: Components in netlist1 but not netlist2.
        extra_components: Components in netlist2 but not netlist1.
        mismatched_connections: Components present in both but with
            different node connections.
        missing_nets: Nets in netlist1 but not netlist2.
        extra_nets: Nets in netlist2 but not netlist1.
        summary: Human-readable summary string.
    """
    passed: bool = True
    missing_components: list[str] = field(default_factory=list)
    extra_components: list[str] = field(default_factory=list)
    mismatched_connections: list[dict[str, Any]] = field(default_factory=list)
    missing_nets: list[str] = field(default_factory=list)
    extra_nets: list[str] = field(default_factory=list)
    summary: str = ""

    def __str__(self) -> str:
        return self.summary


@dataclass
class Netlist:
    """A simple netlist representation for LVS comparison.

    Attributes:
        components: Dict mapping component name -> dict with at least:
            - nodes (list[str]): node connections
            - value (str, optional): component value
        nets: Dict mapping net name -> list of (component_name, pin_index) tuples.
              If not provided, nets are derived from components.
    """
    components: dict[str, dict[str, Any]] = field(default_factory=dict)
    nets: dict[str, list[tuple[str, int]]] = field(default_factory=dict)

    @classmethod
    def from_component_list(cls, components: list[dict[str, Any]]) -> "Netlist":
        """Build a Netlist from a list of component dicts.

        Each dict must have:
            - name (str): component designator
            - nodes (list[str]): connected net/node names
        Optionally:
            - value (str or float): component value
            - prefix (str): component type
        """
        netlist = cls()
        for comp in components:
            name = comp["name"]
            netlist.components[name] = {
                "nodes": list(comp.get("nodes", [])),
                "value": str(comp.get("value", "")),
                "prefix": comp.get("prefix", name[0].lower()),
            }
        netlist._derive_nets()
        return netlist

    def _derive_nets(self) -> None:
        """Derive net connectivity from component node lists."""
        net_map: dict[str, list[tuple[str, int]]] = {}
        for comp_name, comp_data in self.components.items():
            for pin_idx, node_name in enumerate(comp_data.get("nodes", [])):
                if node_name not in net_map:
                    net_map[node_name] = []
                net_map[node_name].append((comp_name, pin_idx))
        self.nets = net_map


class LVSChecker:
    """Layout vs Schematic checker.

    Compares two netlists and produces a detailed report of any
    discrepancies found.

    Usage:
        checker = LVSChecker()
        report = checker.compare(schematic_netlist, layout_netlist)
        if not report.passed:
            print(report.summary)
    """

    def compare(self, netlist1: Netlist, netlist2: Netlist) -> LVSReport:
        """Compare two netlists and return an LVS report.

        Args:
            netlist1: Reference netlist (typically from schematic).
            netlist2: Comparison netlist (typically from layout).

        Returns:
            LVSReport with comparison results.
        """
        report = LVSReport()

        # --- Component comparison ---
        names1 = set(netlist1.components.keys())
        names2 = set(netlist2.components.keys())

        missing = sorted(names1 - names2)
        extra = sorted(names2 - names1)

        if missing:
            report.missing_components = missing
            report.passed = False

        if extra:
            report.extra_components = extra
            report.passed = False

        # --- Connection comparison for common components ---
        common = names1 & names2
        for name in sorted(common):
            nodes1 = netlist1.components[name].get("nodes", [])
            nodes2 = netlist2.components[name].get("nodes", [])
            if nodes1 != nodes2:
                report.mismatched_connections.append({
                    "component": name,
                    "netlist1_nodes": nodes1,
                    "netlist2_nodes": nodes2,
                })
                report.passed = False

        # --- Net comparison ---
        net_names1 = set(netlist1.nets.keys())
        net_names2 = set(netlist2.nets.keys())

        missing_nets = sorted(net_names1 - net_names2)
        extra_nets = sorted(net_names2 - net_names1)

        if missing_nets:
            report.missing_nets = missing_nets
            report.passed = False

        if extra_nets:
            report.extra_nets = extra_nets
            report.passed = False

        # --- Build summary ---
        report.summary = self._build_summary(report)
        return report

    def _build_summary(self, report: LVSReport) -> str:
        """Build a human-readable summary string."""
        if report.passed:
            return "LVS PASSED: Netlists match."

        parts: list[str] = ["LVS FAILED:"]

        if report.missing_components:
            parts.append(
                "  Missing components (in reference but not layout): {}".format(
                    ", ".join(report.missing_components)
                )
            )

        if report.extra_components:
            parts.append(
                "  Extra components (in layout but not reference): {}".format(
                    ", ".join(report.extra_components)
                )
            )

        if report.mismatched_connections:
            for mc in report.mismatched_connections:
                parts.append(
                    "  Mismatched connections for {}: reference={} layout={}".format(
                        mc["component"], mc["netlist1_nodes"], mc["netlist2_nodes"]
                    )
                )

        if report.missing_nets:
            parts.append(
                "  Missing nets: {}".format(", ".join(report.missing_nets))
            )

        if report.extra_nets:
            parts.append(
                "  Extra nets: {}".format(", ".join(report.extra_nets))
            )

        return "\n".join(parts)
