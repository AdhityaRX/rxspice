"""Inductor Model.

V = L * dI/dt. Supports initial condition IC=I0.
For AC: Y = 1/(j*w*L)
For transient: companion model

Reference: SRD Section 6.1
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional
from core.models.base_model import BaseModel


class Inductor(BaseModel):
    """Linear inductor with initial condition support."""

    def __init__(self, name: str, nodes: list[int], value: float,
                 params: Optional[dict[str, float]] = None):
        super().__init__(name, nodes, value, params)
        self.ic = self.params.get("IC")
        self._i_prev = self.ic if self.ic is not None else 0.0
        self._v_prev = 0.0

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        """DC: inductor is short circuit — modeled as voltage source V=0."""
        if vs_index is None:
            return
        n1 = self._node_idx(self.nodes[0], node_map)
        n2 = self._node_idx(self.nodes[1], node_map)
        k = vs_index
        if n1 is not None:
            matrix.add(n1, k, 1.0)
            matrix.add(k, n1, 1.0)
        if n2 is not None:
            matrix.add(n2, k, -1.0)
            matrix.add(k, n2, -1.0)
        rhs[k] = 0.0

    def ac_stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
                 omega: float, vs_index: Optional[int] = None) -> None:
        """AC: Y = 1/(j*w*L)."""
        if omega == 0:
            self.stamp(matrix, rhs, node_map, vs_index)
            return
        y = 1.0 / (1j * omega * self.value)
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
        """Trapezoidal companion: R_eq = 2L/h, V_eq = R_eq*I(n) + V_history."""
        r_eq = 2.0 * self.value / h
        g_eq = 1.0 / r_eq
        self._stamp_conductance(matrix, self.nodes[0], self.nodes[1], g_eq, node_map)

        # History: equivalent current source
        i_eq = self._i_prev + (h / (2.0 * self.value)) * self._v_prev
        self._stamp_current(rhs, self.nodes[0], i_eq, node_map)
        self._stamp_current(rhs, self.nodes[1], -i_eq, node_map)

    def update_history(self, voltages: dict[int, float], h: float) -> None:
        v1 = voltages.get(self.nodes[0], 0.0)
        v2 = voltages.get(self.nodes[1], 0.0)
        v_across = v1 - v2
        self._i_prev = self._i_prev + (h / (2.0 * self.value)) * (v_across + self._v_prev)
        self._v_prev = v_across

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        return {"current": self._i_prev, "flux": self.value * self._i_prev}
