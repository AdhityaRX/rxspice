"""SPICE Netlist Generator.

Generates a valid SPICE netlist text from a Circuit object.
Supports round-trip: parse -> modify -> generate.

Reference: CircuitForge Pro SRD - Netlist Module
"""

from __future__ import annotations

from typing import Any, Optional

from core.netlist.parser import Circuit
from core.netlist.ast_nodes import (
    ComponentNode, DirectiveNode, ModelNode, SubcircuitNode,
)
from core.netlist.tokenizer import ENGINEERING_SUFFIXES


def _format_value(value: float) -> str:
    """Format a numeric value using engineering suffixes where appropriate."""
    if value == 0:
        return "0"

    abs_val = abs(value)
    sign = "-" if value < 0 else ""

    # Try to find a clean engineering suffix
    # Ordered from largest to smallest multiplier
    suffix_table = [
        (1e12, "T"),
        (1e9,  "G"),
        (1e6,  "Meg"),
        (1e3,  "k"),
        (1.0,  ""),
        (1e-3, "m"),
        (1e-6, "u"),
        (1e-9, "n"),
        (1e-12, "p"),
        (1e-15, "f"),
    ]

    for mult, suffix in suffix_table:
        scaled = abs_val / mult
        if 1.0 <= scaled < 1000.0 or (suffix == "" and abs_val >= 1.0):
            # Format without trailing zeros
            if scaled == int(scaled):
                return f"{sign}{int(scaled)}{suffix}"
            else:
                formatted = f"{sign}{scaled:g}{suffix}"
                return formatted

    # Fallback to scientific notation
    return f"{value:g}"


def _format_source_params(source_type: str, source_params: list[Any]) -> str:
    """Format source function call."""
    if not source_params:
        return source_type

    param_strs: list[str] = []
    for p in source_params:
        if isinstance(p, float):
            param_strs.append(_format_value(p))
        elif isinstance(p, (int,)):
            param_strs.append(str(p))
        else:
            param_strs.append(str(p))

    if source_type == "DC":
        return f"{param_strs[0]}" if len(param_strs) == 1 else f"DC {' '.join(param_strs)}"

    return f"{source_type}({' '.join(param_strs)})"


class NetlistGenerator:
    """Generate SPICE netlist text from a Circuit object.

    Usage:
        gen = NetlistGenerator()
        text = gen.generate(circuit)
    """

    def __init__(self, indent: str = "  ") -> None:
        self._indent = indent

    def generate(self, circuit: Circuit) -> str:
        """Generate a complete SPICE netlist string."""
        lines: list[str] = []

        # Title
        if circuit.title:
            lines.append(f"* {circuit.title}")
        else:
            lines.append("* SPICE Netlist")

        lines.append("")

        # Parameters
        for pnode in circuit.raw_params:
            lines.append(f".param {pnode.name}={pnode.value_str}")

        if circuit.raw_params:
            lines.append("")

        # Models
        for model in circuit.models:
            lines.append(self._generate_model(model))

        if circuit.models:
            lines.append("")

        # Subcircuits
        for subckt in circuit.subcircuits:
            lines.extend(self._generate_subcircuit(subckt))
            lines.append("")

        # Components
        for comp in circuit.components:
            lines.append(self._generate_component(comp))

        lines.append("")

        # Directives
        for directive in circuit.directives:
            lines.append(self._generate_directive(directive))

        # End
        lines.append(".end")
        lines.append("")

        return "\n".join(lines)

    def _generate_component(self, comp: ComponentNode) -> str:
        """Generate a component instance line."""
        parts: list[str] = [comp.name]
        parts.extend(comp.nodes)

        # Model name (for semiconductors / subcircuit instances)
        if comp.model_name and comp.prefix in ("d", "q", "j", "m", "x"):
            parts.append(comp.model_name)

        # Value
        if comp.value_expr is not None:
            parts.append(f"{{{comp.value_expr.expression}}}")
        elif comp.value is not None and comp.prefix not in ("d", "q", "j", "m", "x"):
            if comp.source_type and comp.source_type != "DC":
                parts.append(
                    _format_source_params(comp.source_type, comp.source_params)
                )
            else:
                parts.append(_format_value(comp.value))
        elif comp.source_type:
            parts.append(
                _format_source_params(comp.source_type, comp.source_params)
            )

        # Instance parameters
        for key, val in comp.params.items():
            parts.append(f"{key}={val}")

        return " ".join(parts)

    def _generate_model(self, model: ModelNode) -> str:
        """Generate a .model line."""
        params_str = " ".join(
            f"{k}={_format_value(v)}" for k, v in model.params.items()
        )
        if params_str:
            return f".model {model.name} {model.model_type} ({params_str})"
        return f".model {model.name} {model.model_type}"

    def _generate_subcircuit(self, subckt: SubcircuitNode) -> list[str]:
        """Generate .subckt ... .ends block."""
        lines: list[str] = []
        header_parts = [".subckt", subckt.name] + subckt.ports
        for key, val in subckt.params.items():
            header_parts.append(f"{key}={val}")
        lines.append(" ".join(header_parts))

        for model in subckt.models:
            lines.append(self._indent + self._generate_model(model))

        for comp in subckt.components:
            lines.append(self._indent + self._generate_component(comp))

        for directive in subckt.directives:
            lines.append(self._indent + self._generate_directive(directive))

        lines.append(f".ends {subckt.name}")
        return lines

    def _generate_directive(self, directive: DirectiveNode) -> str:
        """Generate a directive line."""
        parts: list[str] = [directive.name]
        parts.extend(directive.args)
        for key, val in directive.params.items():
            parts.append(f"{key}={val}")
        return " ".join(parts)
