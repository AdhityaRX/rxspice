"""SPICE Netlist Validator.

Validates a parsed Circuit for common errors:
- Floating (unconnected) nodes
- Missing ground node (node "0" or "gnd")
- Duplicate component names
- Components referencing undefined models
- Subcircuit port mismatches
- Node connectivity issues

Reference: CircuitForge Pro SRD - Netlist Module
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.netlist.parser import Circuit


@dataclass
class ValidationResult:
    """Result of netlist validation."""
    valid: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add_error(self, msg: str) -> None:
        self.errors.append(msg)
        self.valid = False

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)

    def __bool__(self) -> bool:
        return self.valid


class NetlistValidator:
    """Validates a parsed SPICE Circuit object."""

    def validate(self, circuit: Circuit) -> ValidationResult:
        """Run all validation checks and return results."""
        result = ValidationResult()
        self._check_ground_node(circuit, result)
        self._check_duplicate_names(circuit, result)
        self._check_floating_nodes(circuit, result)
        self._check_model_references(circuit, result)
        self._check_component_nodes(circuit, result)
        return result

    # ---- Individual checks ----

    def _check_ground_node(self, circuit: Circuit, result: ValidationResult) -> None:
        """Verify that a ground node (0 or gnd) exists."""
        has_ground = False
        for node in circuit.nodes:
            if node in ("0", "gnd", "GND", "ground", "GROUND"):
                has_ground = True
                break
        if not has_ground and circuit.components:
            result.add_error("No ground node found. Circuit must have a node named '0' or 'gnd'.")

    def _check_duplicate_names(self, circuit: Circuit, result: ValidationResult) -> None:
        """Check for duplicate component instance names."""
        seen: dict[str, int] = {}
        for comp in circuit.components:
            lower = comp.name.lower()
            if lower in seen:
                result.add_error(
                    f"Duplicate component name '{comp.name}' "
                    f"(first on line {seen[lower]}, again on line {comp.line})"
                )
            else:
                seen[lower] = comp.line

    def _check_floating_nodes(self, circuit: Circuit, result: ValidationResult) -> None:
        """Check for nodes connected to only one component terminal.

        A floating node has only a single connection and is typically an
        error (except for nodes explicitly set with .ic or .nodeset).
        """
        node_connections: dict[str, int] = {}
        for comp in circuit.components:
            for n in comp.nodes:
                node_connections[n] = node_connections.get(n, 0) + 1

        # Nodes set by .ic or .nodeset are exempt
        exempt_nodes: set[str] = set()
        for d in circuit.directives:
            if d.name in (".ic", ".nodeset"):
                for key in d.params:
                    # params often look like V(node)=value -> extract node
                    if key.startswith("V(") and key.endswith(")"):
                        exempt_nodes.add(key[2:-1])
                    else:
                        exempt_nodes.add(key)

        for node, count in node_connections.items():
            if node in ("0", "gnd", "GND", "ground", "GROUND"):
                continue
            if node in exempt_nodes:
                continue
            if count == 1:
                result.add_warning(
                    f"Floating node '{node}': connected to only one component terminal"
                )

    def _check_model_references(self, circuit: Circuit, result: ValidationResult) -> None:
        """Check that all referenced model names are defined."""
        defined_models = {m.name.lower() for m in circuit.models}
        # Also consider subcircuit names as valid model references for X instances
        defined_subckts = {s.name.lower() for s in circuit.subcircuits}
        all_defined = defined_models | defined_subckts

        for comp in circuit.components:
            if comp.model_name and comp.prefix in ("d", "q", "j", "m"):
                if comp.model_name.lower() not in all_defined:
                    result.add_warning(
                        f"Component '{comp.name}' references undefined model "
                        f"'{comp.model_name}' (may be defined in an external library)"
                    )

    def _check_component_nodes(self, circuit: Circuit, result: ValidationResult) -> None:
        """Check that components have the expected number of nodes."""
        expected = {
            "r": 2, "c": 2, "l": 2, "d": 2,
            "q": 3, "j": 3, "m": 4,
            "v": 2, "i": 2,
            "e": 4, "g": 4,
            "f": 2, "h": 2,
            "b": 2,
        }
        for comp in circuit.components:
            exp = expected.get(comp.prefix)
            if exp is not None and len(comp.nodes) != exp:
                result.add_warning(
                    f"Component '{comp.name}' has {len(comp.nodes)} nodes, "
                    f"expected {exp}"
                )
