"""Abstract Base Device Model.

All circuit component models inherit from BaseModel and implement:
- stamp(): Add MNA stamps to system matrix
- linearize(): Return linearized conductance/current for NR
- evaluate(): Compute current given node voltages
- ac_stamp(): Add AC small-signal stamps

Reference: SRD Section 6.1
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional, Any
from dataclasses import dataclass, field
import numpy as np
from numpy.typing import NDArray


@dataclass
class DeviceParams:
    """Container for device model parameters."""
    params: dict[str, float] = field(default_factory=dict)

    def get(self, name: str, default: float = 0.0) -> float:
        return self.params.get(name, default)

    def set(self, name: str, value: float) -> None:
        self.params[name] = value


class BaseModel(ABC):
    """Abstract base class for all circuit component models."""

    def __init__(self, name: str, nodes: list[int], value: float = 0.0,
                 params: Optional[dict[str, float]] = None):
        self.name = name
        self.nodes = nodes
        self.value = value
        self.params = DeviceParams(params or {})
        self.temperature = 300.15  # Default 27°C in Kelvin

    @abstractmethod
    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        """Add DC MNA stamps to the system matrix and RHS."""
        ...

    @abstractmethod
    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        """Evaluate device currents at given node voltages.

        Returns dict of {terminal_name: current}.
        """
        ...

    def linearize(self, voltages: dict[int, float]) -> tuple[dict, dict]:
        """Linearize device around operating point for NR.

        Returns:
            (conductances: {(ni,nj): g}, current_sources: {node: i})
        """
        return {}, {}

    def ac_stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
                 omega: float, vs_index: Optional[int] = None) -> None:
        """Add AC small-signal stamps at angular frequency omega."""
        self.stamp(matrix, rhs, node_map, vs_index)

    def set_temperature(self, temp_celsius: float) -> None:
        """Set device temperature in Celsius."""
        self.temperature = temp_celsius + 273.15

    @property
    def temp_celsius(self) -> float:
        return self.temperature - 273.15

    @property
    def thermal_voltage(self) -> float:
        """kT/q at current temperature."""
        k = 1.380649e-23  # Boltzmann
        q = 1.602176634e-19  # electron charge
        return k * self.temperature / q

    def _node_idx(self, node: int, node_map: dict[int, int]) -> Optional[int]:
        """Get matrix index for a node. None for ground."""
        if node == 0:
            return None
        return node_map.get(node)

    def _stamp_conductance(self, matrix, n1: int, n2: int, g: float,
                           node_map: dict[int, int]) -> None:
        """Helper: stamp conductance g between nodes n1 and n2."""
        i = self._node_idx(n1, node_map)
        j = self._node_idx(n2, node_map)
        if i is not None:
            matrix.add(i, i, g)
        if j is not None:
            matrix.add(j, j, g)
        if i is not None and j is not None:
            matrix.add(i, j, -g)
            matrix.add(j, i, -g)

    def _stamp_current(self, rhs: NDArray, node: int, current: float,
                       node_map: dict[int, int]) -> None:
        """Helper: stamp current source into node."""
        idx = self._node_idx(node, node_map)
        if idx is not None:
            rhs[idx] += current
