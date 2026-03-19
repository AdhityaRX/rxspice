"""BJT Model — Ebers-Moll.

Ic = Is*(exp(Vbe/Vt) - 1) - Is/Br*(exp(Vbc/Vt) - 1)
Ib = Is/Bf*(exp(Vbe/Vt) - 1) + Is/Br*(exp(Vbc/Vt) - 1)
Ie = -(Ic + Ib)

Parameters: Is, Bf, Br, Vaf, Cje, Cjc, Tf, Tr

Reference: SRD Section 6.1, Table 6
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional
from core.models.base_model import BaseModel


class BJT(BaseModel):
    """Ebers-Moll BJT model (NPN and PNP)."""

    DEFAULT_PARAMS = {
        "IS": 1e-14,   # Saturation current
        "BF": 100.0,   # Forward beta
        "BR": 1.0,     # Reverse beta
        "VAF": float("inf"),  # Forward Early voltage
        "VAR": float("inf"),  # Reverse Early voltage
        "NF": 1.0,     # Forward emission coefficient
        "NR": 1.0,     # Reverse emission coefficient
        "CJE": 0.0,    # BE junction capacitance
        "CJC": 0.0,    # BC junction capacitance
        "TF": 0.0,     # Forward transit time
        "TR": 0.0,     # Reverse transit time
        "RB": 0.0,     # Base resistance
        "RC": 0.0,     # Collector resistance
        "RE": 0.0,     # Emitter resistance
        "GMIN": 1e-12,
    }

    def __init__(self, name: str, nodes: list[int], value: float = 0.0,
                 params: Optional[dict[str, float]] = None,
                 polarity: str = "NPN"):
        """
        Args:
            nodes: [collector, base, emitter]
            polarity: "NPN" or "PNP"
        """
        merged = {**self.DEFAULT_PARAMS, **(params or {})}
        super().__init__(name, nodes, value, merged)
        self.polarity = polarity
        self._sign = 1.0 if polarity == "NPN" else -1.0

    def _safe_exp(self, x: float) -> float:
        """Clamped exponential to prevent overflow."""
        return np.exp(min(x, 40.0))

    def compute_currents(self, vbe: float, vbc: float) -> tuple[float, float, float]:
        """Compute Ic, Ib, Ie from junction voltages.

        For PNP, vbe and vbc signs are flipped internally.
        """
        s = self._sign
        vbe_int = s * vbe
        vbc_int = s * vbc

        Is = self.params.get("IS")
        Bf = self.params.get("BF")
        Br = self.params.get("BR")
        Nf = self.params.get("NF")
        Nr = self.params.get("NR")
        Vaf = self.params.get("VAF")
        Vt = self.thermal_voltage
        gmin = self.params.get("GMIN")

        # Forward and reverse currents
        if_val = Is * (self._safe_exp(vbe_int / (Nf * Vt)) - 1)
        ir_val = Is * (self._safe_exp(vbc_int / (Nr * Vt)) - 1)

        # Early effect
        early_fwd = 1.0
        if Vaf != float("inf") and Vaf > 0:
            vce = vbe_int - vbc_int
            early_fwd = 1.0 + vce / Vaf

        Ic = s * (if_val * early_fwd - ir_val / Br) + gmin * (vbe - vbc)
        Ib = s * (if_val / Bf + ir_val / Br)
        Ie = -(Ic + Ib)

        return Ic, Ib, Ie

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        pass  # Nonlinear — stamped during NR

    def stamp_linearized(self, matrix, rhs: NDArray,
                          node_map: dict[int, int],
                          voltages: dict[int, float]) -> None:
        """Stamp linearized BJT for NR iteration."""
        nc, nb, ne = self.nodes[0], self.nodes[1], self.nodes[2]
        vc = voltages.get(nc, 0.0)
        vb = voltages.get(nb, 0.0)
        ve = voltages.get(ne, 0.0)

        vbe = vb - ve
        vbc = vb - vc

        Is = self.params.get("IS")
        Bf = self.params.get("BF")
        Br = self.params.get("BR")
        Nf = self.params.get("NF")
        Nr = self.params.get("NR")
        Vt = self.thermal_voltage
        gmin = self.params.get("GMIN")
        s = self._sign

        vbe_int = s * vbe
        vbc_int = s * vbc

        # Transconductances
        gbe = Is / (Nf * Vt) * self._safe_exp(vbe_int / (Nf * Vt))
        gbc = Is / (Nr * Vt) * self._safe_exp(vbc_int / (Nr * Vt))

        # Ebers-Moll conductances
        gmf = gbe  # Forward gm
        gmr = gbc  # Reverse gm

        Ic, Ib, Ie = self.compute_currents(vbe, vbc)

        # Stamp BE junction
        gbe_total = gbe / Bf + gmin
        self._stamp_conductance(matrix, nb, ne, gbe_total, node_map)

        # Stamp BC junction
        gbc_total = gbc / Br + gmin
        self._stamp_conductance(matrix, nb, nc, gbc_total, node_map)

        # Stamp collector current (controlled by Vbe)
        ic_b = self._node_idx(nc, node_map)
        ie_b = self._node_idx(ne, node_map)
        ib_b = self._node_idx(nb, node_map)

        if ic_b is not None and ib_b is not None:
            matrix.add(ic_b, ib_b, s * gmf)
        if ic_b is not None and ie_b is not None:
            matrix.add(ic_b, ie_b, -s * gmf)

        # Current source equivalents
        i_eq_b = Ib - gbe_total * vbe - gbc_total * vbc
        i_eq_c = Ic - s * gmf * vbe + gbc / Br * vbc

        self._stamp_current(rhs, nb, -i_eq_b, node_map)
        self._stamp_current(rhs, nc, -i_eq_c, node_map)
        self._stamp_current(rhs, ne, i_eq_b + i_eq_c, node_map)

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        nc, nb, ne = self.nodes[0], self.nodes[1], self.nodes[2]
        vc = voltages.get(nc, 0.0)
        vb = voltages.get(nb, 0.0)
        ve = voltages.get(ne, 0.0)
        Ic, Ib, Ie = self.compute_currents(vb - ve, vb - vc)
        return {"Ic": Ic, "Ib": Ib, "Ie": Ie, "Vbe": vb - ve, "Vce": vc - ve}
