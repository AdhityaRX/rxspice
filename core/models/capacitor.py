"""Capacitor Model.

I = C * dV/dt. Supports initial condition IC=V0.
For AC: Y = j*w*C
For transient: companion model (trapezoidal or Gear-2)

Reference: SRD Section 6.1
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional
from core.models.base_model import BaseModel


class Capacitor(BaseModel):
    """Linear capacitor with initial condition support."""

    def __init__(self, name: str, nodes: list[int], value: float,
                 params: Optional[dict[str, float]] = None):
        super().__init__(name, nodes, value, params)
        self.ic = self.params.get("IC")  # Initial voltage
        self._v_prev = 0.0  # Previous voltage for transient
        self._v_prev2 = 0.0  # Two steps back for Gear-2
        self._i_prev = 0.0

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        """DC: capacitor is open circuit — no stamp."""
        pass

    def ac_stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
                 omega: float, vs_index: Optional[int] = None) -> None:
        """AC: Y = j*w*C stamped as conductance."""
        y = 1j * omega * self.value
        i = self._node_idx(self.nodes[0], node_map)
        j = self._node_idx(self.nodes[1], node_map)
        if i is not None:
            matrix.add(i, i, y)
        if j is not None:
            matrix.add(j, j, y)
        if i is not None and j is not None:
            matrix.add(i, j, -y)
            matrix.add(j, i, -y)

    def stamp_companion_trap(self, matrix, rhs: NDArray,
                              node_map: dict[int, int], h: float) -> None:
        """Stamp trapezoidal companion model.

        G_eq = 2C/h
        I_eq = G_eq * V(n) + I_history
        where I_history = G_eq * V(n-1) + I(n-1)
        """
        g_eq = 2.0 * self.value / h
        self._stamp_conductance(matrix, self.nodes[0], self.nodes[1], g_eq, node_map)

        # History current source
        i_history = g_eq * self._v_prev + self._i_prev
        self._stamp_current(rhs, self.nodes[0], -i_history, node_map)
        self._stamp_current(rhs, self.nodes[1], i_history, node_map)

    def stamp_companion_gear2(self, matrix, rhs: NDArray,
                               node_map: dict[int, int], h: float) -> None:
        """Stamp Gear-2 (BDF-2) companion model.

        G_eq = 3C/(2h)
        I_eq = (2C/h)*V(n-1) - (C/(2h))*V(n-2)
        """
        g_eq = 3.0 * self.value / (2.0 * h)
        self._stamp_conductance(matrix, self.nodes[0], self.nodes[1], g_eq, node_map)

        i_hist = (2.0 * self.value / h) * self._v_prev - (self.value / (2.0 * h)) * self._v_prev2
        self._stamp_current(rhs, self.nodes[0], -i_hist, node_map)
        self._stamp_current(rhs, self.nodes[1], i_hist, node_map)

    def update_history(self, voltages: dict[int, float], h: float) -> None:
        """Update history values after a successful timestep."""
        v1 = voltages.get(self.nodes[0], 0.0)
        v2 = voltages.get(self.nodes[1], 0.0)
        v_across = v1 - v2
        self._i_prev = self.value * (v_across - self._v_prev) * 2.0 / h - self._i_prev
        self._v_prev2 = self._v_prev
        self._v_prev = v_across

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        v1 = voltages.get(self.nodes[0], 0.0)
        v2 = voltages.get(self.nodes[1], 0.0)
        return {"voltage": v1 - v2, "charge": self.value * (v1 - v2)}
