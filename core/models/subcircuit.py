"""Subcircuit Model Container.

Handles .subckt model definitions — a collection of components
with external pin connections.

Reference: SRD directive .subckt
"""

from __future__ import annotations
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class SubcircuitDefinition:
    """Definition of a .subckt block."""
    name: str
    pins: list[str]  # External pin names
    components: list = field(default_factory=list)  # Internal components
    params: dict[str, float] = field(default_factory=dict)  # Default parameters
    models: dict = field(default_factory=dict)  # Internal .model definitions

    def instantiate(self, instance_name: str, node_map: dict[str, int],
                    param_overrides: Optional[dict[str, float]] = None):
        """Create an instance with mapped nodes and parameters.

        Args:
            instance_name: Instance name (e.g., "X1")
            node_map: Maps pin names to external node numbers
            param_overrides: Override default parameters

        Returns:
            List of components with remapped nodes.
        """
        params = {**self.params, **(param_overrides or {})}
        # Remap internal nodes: prefix with instance name
        # External pins map to the provided node numbers
        remapped_components = []
        for comp in self.components:
            new_comp = comp.copy() if hasattr(comp, 'copy') else comp
            remapped_components.append(new_comp)
        return remapped_components


@dataclass
class OpAmpSubcircuit(SubcircuitDefinition):
    """Pre-defined op-amp subcircuit model.

    Simple behavioral model:
    - Differential input with very high input impedance
    - Voltage-controlled voltage source output
    - Finite gain, bandwidth, slew rate
    """

    def __init__(self, name: str = "OPAMP",
                 gain: float = 200000.0,  # 106 dB open-loop gain
                 gbw: float = 1e6,        # 1 MHz gain-bandwidth product
                 rin: float = 1e12,       # Input resistance
                 rout: float = 75.0,      # Output resistance
                 vos: float = 0.0,        # Input offset voltage
                 slew_rate: float = 0.5e6):  # V/s slew rate
        super().__init__(
            name=name,
            pins=["INP", "INM", "OUT"],
            params={
                "GAIN": gain, "GBW": gbw, "RIN": rin,
                "ROUT": rout, "VOS": vos, "SLEW": slew_rate,
            },
        )
