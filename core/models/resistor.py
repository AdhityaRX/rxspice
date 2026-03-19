"""Resistor Model.

V = I*R with temperature dependence: R(T) = R0*(1 + TC1*(T-T0) + TC2*(T-T0)^2)

Reference: SRD Section 6.1
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional
from core.models.base_model import BaseModel


class Resistor(BaseModel):
    """Linear resistor with optional temperature coefficients."""

    def __init__(self, name: str, nodes: list[int], value: float,
                 params: Optional[dict[str, float]] = None):
        super().__init__(name, nodes, value, params)
        self.tc1 = self.params.get("TC1", 0.0)
        self.tc2 = self.params.get("TC2", 0.0)
        self.tnom = self.params.get("TNOM", 27.0)  # Nominal temp in °C

    @property
    def resistance(self) -> float:
        """Temperature-adjusted resistance."""
        dt = self.temp_celsius - self.tnom
        return self.value * (1 + self.tc1 * dt + self.tc2 * dt * dt)

    @property
    def conductance(self) -> float:
        r = self.resistance
        return 1.0 / r if r != 0 else 1e15

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        g = self.conductance
        self._stamp_conductance(matrix, self.nodes[0], self.nodes[1], g, node_map)

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        v1 = voltages.get(self.nodes[0], 0.0)
        v2 = voltages.get(self.nodes[1], 0.0)
        current = (v1 - v2) * self.conductance
        return {"current": current, "power": current * (v1 - v2)}

    def ac_stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
                 omega: float, vs_index: Optional[int] = None) -> None:
        self.stamp(matrix, rhs, node_map, vs_index)
