"""KiCad Export Module for CircuitForge Pro.

Exports CircuitForge schematics and netlists to KiCad-compatible formats,
including .kicad_sch schematics and KiCad netlist files.

Reference: CircuitForge Pro SRD - PCB Integration Module
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Optional


# ---------------------------------------------------------------------------
# CircuitForge component prefix -> KiCad library symbol mapping
# ---------------------------------------------------------------------------

KICAD_SYMBOL_MAP: dict[str, str] = {
    "r": "Device:R",
    "c": "Device:C",
    "l": "Device:L",
    "d": "Diode:D",
    "q": "Transistor_BJT:BC547",
    "m": "Transistor_FET:BSS138",
    "j": "Transistor_FET:J201",
    "v": "Simulation_SPICE:VDC",
    "i": "Simulation_SPICE:IDC",
    "e": "Simulation_SPICE:VCVS",
    "f": "Simulation_SPICE:CCCS",
    "g": "Simulation_SPICE:VCCS",
    "h": "Simulation_SPICE:CCVS",
    "b": "Simulation_SPICE:BSOURCE",
    "x": "Simulation_SPICE:SUBCKT",
    "k": "Device:Transformer_1P_1S",
    "s": "Simulation_SPICE:SW",
    "w": "Simulation_SPICE:CSW",
    "t": "Device:Transmission_Line",
}

# KiCad default footprint mapping by component prefix
KICAD_FOOTPRINT_MAP: dict[str, str] = {
    "r": "Resistor_SMD:R_0805_2012Metric",
    "c": "Capacitor_SMD:C_0805_2012Metric",
    "l": "Inductor_SMD:L_0805_2012Metric",
    "d": "Diode_SMD:D_SOD-123",
    "q": "Package_TO_SOT_SMD:SOT-23",
    "m": "Package_TO_SOT_SMD:SOT-23",
    "j": "Package_TO_SOT_SMD:SOT-23",
}


def _generate_uuid() -> str:
    """Generate a KiCad-style UUID string."""
    return str(uuid.uuid4())


@dataclass
class NetlistComponent:
    """A component entry in the KiCad netlist."""
    ref: str
    value: str
    footprint: str
    lib_symbol: str
    pins: list[tuple[str, str]] = field(default_factory=list)  # (pin_number, net_name)


@dataclass
class NetlistNet:
    """A net entry in the KiCad netlist."""
    code: int
    name: str
    nodes: list[tuple[str, str]] = field(default_factory=list)  # (component_ref, pin_number)


class KiCadExporter:
    """Exports CircuitForge circuit data to KiCad-compatible formats.

    Supports generation of:
    - KiCad netlist XML (.net) for PCB layout
    - KiCad schematic structure (.kicad_sch) skeleton

    Usage:
        exporter = KiCadExporter(components, nets)
        netlist_xml = exporter.generate_kicad_netlist()
        schematic = exporter.generate_kicad_schematic()
    """

    def __init__(
        self,
        components: list[dict[str, Any]],
        nets: Optional[list[dict[str, Any]]] = None,
    ) -> None:
        """Initialize the exporter.

        Args:
            components: List of component dicts with keys:
                - name (str): designator, e.g. "R1"
                - value (str): component value, e.g. "1k"
                - nodes (list[str]): connected node names
                - prefix (str): component type letter, e.g. "r"
            nets: Optional explicit net definitions. If not provided, nets
                  are derived from the components' node connections.
        """
        self._components = components
        self._nets = nets
        self._netlist_components: list[NetlistComponent] = []
        self._netlist_nets: list[NetlistNet] = []
        self._build_internal()

    # ------------------------------------------------------------------
    # Internal construction
    # ------------------------------------------------------------------

    def _build_internal(self) -> None:
        """Build internal netlist representation from input data."""
        # Build components
        for comp in self._components:
            prefix = comp.get("prefix", comp["name"][0].lower())
            lib_symbol = self.map_symbol(prefix)
            footprint = KICAD_FOOTPRINT_MAP.get(prefix, "")
            value_str = str(comp.get("value", ""))

            pins: list[tuple[str, str]] = []
            for idx, node in enumerate(comp.get("nodes", []), start=1):
                pins.append((str(idx), node))

            self._netlist_components.append(
                NetlistComponent(
                    ref=comp["name"],
                    value=value_str,
                    footprint=footprint,
                    lib_symbol=lib_symbol,
                    pins=pins,
                )
            )

        # Build nets from component connections (or explicit nets)
        if self._nets is not None:
            for idx, net in enumerate(self._nets, start=1):
                self._netlist_nets.append(
                    NetlistNet(
                        code=idx,
                        name=net["name"],
                        nodes=[(n["ref"], n["pin"]) for n in net.get("nodes", [])],
                    )
                )
        else:
            self._derive_nets()

    def _derive_nets(self) -> None:
        """Derive net list from component node connections."""
        net_map: dict[str, list[tuple[str, str]]] = {}
        for comp in self._netlist_components:
            for pin_num, net_name in comp.pins:
                if net_name not in net_map:
                    net_map[net_name] = []
                net_map[net_name].append((comp.ref, pin_num))

        for idx, (net_name, nodes) in enumerate(sorted(net_map.items()), start=1):
            self._netlist_nets.append(
                NetlistNet(code=idx, name=net_name, nodes=nodes)
            )

    # ------------------------------------------------------------------
    # Public: symbol mapping
    # ------------------------------------------------------------------

    @staticmethod
    def map_symbol(prefix: str) -> str:
        """Map a CircuitForge component prefix to a KiCad library symbol.

        Args:
            prefix: Single-letter component prefix (e.g. "r", "c").

        Returns:
            KiCad library:symbol string.
        """
        return KICAD_SYMBOL_MAP.get(prefix.lower(), f"Device:{prefix.upper()}")

    # ------------------------------------------------------------------
    # Public: KiCad netlist generation
    # ------------------------------------------------------------------

    def generate_kicad_netlist(self) -> str:
        """Generate a KiCad-compatible netlist in XML format.

        Returns:
            String containing the complete KiCad netlist XML.
        """
        lines: list[str] = []
        lines.append('<?xml version="1.0" encoding="UTF-8"?>')
        lines.append('<export version="E">')

        # Design section
        lines.append("  <design>")
        lines.append("    <source>CircuitForge Pro</source>")
        lines.append("    <tool>CircuitForge Pro PCB Integration</tool>")
        lines.append("  </design>")

        # Components section
        lines.append("  <components>")
        for comp in self._netlist_components:
            lines.append("    <comp ref=\"{}\">".format(comp.ref))
            lines.append("      <value>{}</value>".format(comp.value))
            lines.append("      <footprint>{}</footprint>".format(comp.footprint))
            lines.append("      <libsource lib=\"{}\" part=\"{}\"/>".format(
                comp.lib_symbol.split(":")[0] if ":" in comp.lib_symbol else "Device",
                comp.lib_symbol.split(":")[1] if ":" in comp.lib_symbol else comp.lib_symbol,
            ))
            lines.append("    </comp>")
        lines.append("  </components>")

        # Nets section
        lines.append("  <nets>")
        for net in self._netlist_nets:
            lines.append("    <net code=\"{}\" name=\"{}\">".format(net.code, net.name))
            for ref, pin in net.nodes:
                lines.append("      <node ref=\"{}\" pin=\"{}\"/>".format(ref, pin))
            lines.append("    </net>")
        lines.append("  </nets>")

        lines.append("</export>")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Public: KiCad schematic generation
    # ------------------------------------------------------------------

    def generate_kicad_schematic(self) -> str:
        """Generate a KiCad schematic file structure (.kicad_sch).

        Produces a valid skeleton .kicad_sch S-expression with symbol
        placements for each component. This is intended as a starting
        point that can be opened and refined in KiCad's schematic editor.

        Returns:
            String containing the .kicad_sch file content.
        """
        lines: list[str] = []
        lines.append("(kicad_sch (version 20230121) (generator \"circuitforge_pro\")")
        lines.append("")

        # Paper size
        lines.append("  (paper \"A4\")")
        lines.append("")

        # Library symbols declaration
        lines.append("  (lib_symbols")
        seen_symbols: set[str] = set()
        for comp in self._netlist_components:
            if comp.lib_symbol not in seen_symbols:
                seen_symbols.add(comp.lib_symbol)
                lib_name = comp.lib_symbol.split(":")[0] if ":" in comp.lib_symbol else "Device"
                sym_name = comp.lib_symbol.split(":")[1] if ":" in comp.lib_symbol else comp.lib_symbol
                lines.append("    (symbol \"{}:{}\"".format(lib_name, sym_name))
                lines.append("      (property \"Reference\" \"{}\" (at 0 1.27 0)".format(
                    comp.ref[0] if comp.ref else "U"
                ))
                lines.append("        (effects (font (size 1.27 1.27)))")
                lines.append("      )")
                lines.append("      (property \"Value\" \"{}\" (at 0 -1.27 0)".format(sym_name))
                lines.append("        (effects (font (size 1.27 1.27)))")
                lines.append("      )")
                # Pins
                for pin_idx in range(1, 5):
                    lines.append("      (pin passive line (at 0 0 0) (length 2.54)")
                    lines.append("        (name \"{}\" (effects (font (size 1.27 1.27))))".format(pin_idx))
                    lines.append("        (number \"{}\" (effects (font (size 1.27 1.27))))".format(pin_idx))
                    lines.append("      )")
                lines.append("    )")
        lines.append("  )")
        lines.append("")

        # Place symbol instances
        x_pos = 50.0
        y_pos = 50.0
        y_step = 25.0
        for comp in self._netlist_components:
            uid = _generate_uuid()
            lib_name = comp.lib_symbol.split(":")[0] if ":" in comp.lib_symbol else "Device"
            sym_name = comp.lib_symbol.split(":")[1] if ":" in comp.lib_symbol else comp.lib_symbol

            lines.append("  (symbol (lib_id \"{}:{}\") (at {} {} 0) (unit 1)".format(
                lib_name, sym_name, x_pos, y_pos
            ))
            lines.append("    (uuid \"{}\")".format(uid))
            lines.append("    (property \"Reference\" \"{}\" (at {} {} 0)".format(
                comp.ref, x_pos + 5, y_pos
            ))
            lines.append("      (effects (font (size 1.27 1.27)))")
            lines.append("    )")
            lines.append("    (property \"Value\" \"{}\" (at {} {} 0)".format(
                comp.value, x_pos + 5, y_pos - 2.54
            ))
            lines.append("      (effects (font (size 1.27 1.27)))")
            lines.append("    )")
            lines.append("    (property \"Footprint\" \"{}\" (at {} {} 0)".format(
                comp.footprint, x_pos, y_pos
            ))
            lines.append("      (effects (font (size 1.27 1.27)) hide)")
            lines.append("    )")
            lines.append("  )")
            lines.append("")
            y_pos += y_step

        lines.append(")")
        return "\n".join(lines)
