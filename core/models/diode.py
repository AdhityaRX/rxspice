"""Diode Model — Shockley Equation.

I = Is*(exp(Vd/(N*Vt)) - 1) + Vd*gmin

Parameters: Is, N, Rs, Cjo, BV, IBV, Tt
Temperature: Is(T) = Is(T0)*(T/T0)^(XTI/N)*exp(-Eg*(1/T-1/T0)/(N*k))

Reference: SRD Section 6.1, Table 6
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional
from core.models.base_model import BaseModel

# Physical constants
K_BOLTZMANN = 1.380649e-23
Q_ELECTRON = 1.602176634e-19


class Diode(BaseModel):
    """Shockley diode model with temperature dependence."""

    DEFAULT_PARAMS = {
        "IS": 1e-14,   # Saturation current (A)
        "N": 1.0,      # Emission coefficient
        "RS": 0.0,     # Series resistance (ohm)
        "CJO": 0.0,    # Zero-bias junction capacitance (F)
        "BV": 100.0,   # Breakdown voltage (V)
        "IBV": 1e-3,   # Breakdown current (A)
        "TT": 0.0,     # Transit time (s)
        "VJ": 0.7,     # Junction potential (V)
        "M": 0.5,      # Grading coefficient
        "EG": 1.11,    # Bandgap energy (eV)
        "XTI": 3.0,    # Saturation current temperature exponent
        "KF": 0.0,     # Flicker noise coefficient
        "AF": 1.0,     # Flicker noise exponent
        "GMIN": 1e-12, # Minimum conductance
    }

    def __init__(self, name: str, nodes: list[int], value: float = 0.0,
                 params: Optional[dict[str, float]] = None):
        merged = {**self.DEFAULT_PARAMS, **(params or {})}
        super().__init__(name, nodes, value, merged)

    @property
    def Is(self) -> float:
        """Temperature-adjusted saturation current."""
        Is0 = self.params.get("IS")
        T = self.temperature
        T0 = self.params.get("TNOM", 27.0) + 273.15
        N = self.params.get("N")
        XTI = self.params.get("XTI")
        EG = self.params.get("EG")

        if T == T0:
            return Is0

        ratio = T / T0
        return Is0 * ratio ** (XTI / N) * np.exp(-EG * Q_ELECTRON * (1/T - 1/T0) / (N * K_BOLTZMANN))

    def _diode_current(self, vd: float) -> float:
        """Compute diode current I(Vd)."""
        Is = self.Is
        N = self.params.get("N")
        Vt = self.thermal_voltage
        gmin = self.params.get("GMIN")

        # Voltage limiting to prevent overflow
        vd_max = N * Vt * 40  # ~1V for N=1
        vd_clamped = min(vd, vd_max)

        if vd_clamped > -5 * N * Vt:
            current = Is * (np.exp(vd_clamped / (N * Vt)) - 1)
        else:
            current = -Is

        return current + vd * gmin

    def _diode_conductance(self, vd: float) -> float:
        """Compute small-signal conductance dI/dV."""
        Is = self.Is
        N = self.params.get("N")
        Vt = self.thermal_voltage
        gmin = self.params.get("GMIN")

        vd_max = N * Vt * 40
        vd_clamped = min(vd, vd_max)

        if vd_clamped > -5 * N * Vt:
            gd = Is / (N * Vt) * np.exp(vd_clamped / (N * Vt))
        else:
            gd = 0.0

        return gd + gmin

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        """Stamp linearized diode model (for NR iteration)."""
        pass  # Nonlinear — stamped during NR via linearize

    def stamp_linearized(self, matrix, rhs: NDArray,
                          node_map: dict[int, int],
                          voltages: dict[int, float]) -> None:
        """Stamp linearized diode for current NR iteration."""
        v_anode = voltages.get(self.nodes[0], 0.0)
        v_cathode = voltages.get(self.nodes[1], 0.0)
        vd = v_anode - v_cathode

        gd = self._diode_conductance(vd)
        id_val = self._diode_current(vd)

        # Stamp conductance
        self._stamp_conductance(matrix, self.nodes[0], self.nodes[1], gd, node_map)

        # Stamp equivalent current source: I_eq = I(Vd) - gd * Vd
        i_eq = id_val - gd * vd
        self._stamp_current(rhs, self.nodes[0], -i_eq, node_map)
        self._stamp_current(rhs, self.nodes[1], i_eq, node_map)

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        v_anode = voltages.get(self.nodes[0], 0.0)
        v_cathode = voltages.get(self.nodes[1], 0.0)
        vd = v_anode - v_cathode
        current = self._diode_current(vd)
        return {"current": current, "voltage": vd, "power": current * vd}

    def ac_stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
                 omega: float, vs_index: Optional[int] = None) -> None:
        """AC stamp: small-signal conductance at operating point."""
        # gd should be computed from the DC operating point
        # For now, use a default forward-bias conductance
        gd = self.params.get("GMIN")
        self._stamp_conductance(matrix, self.nodes[0], self.nodes[1], gd, node_map)
