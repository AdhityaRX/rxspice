"""MOSFET Model — Level 1 (Shichman-Hodges).

Cutoff (Vgs < Vth): Id = 0
Linear (Vds < Vgs-Vth): Id = Kp*(W/L)*((Vgs-Vth)*Vds - Vds^2/2)*(1+Lambda*Vds)
Saturation (Vds >= Vgs-Vth): Id = Kp/2*(W/L)*(Vgs-Vth)^2*(1+Lambda*Vds)

Also implements VDMOS model for power MOSFETs.

Reference: SRD Section 6.1, Table 6
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional
from core.models.base_model import BaseModel


class MOSFET(BaseModel):
    """Level 1 MOSFET model."""

    DEFAULT_PARAMS = {
        "VTO": 1.0,      # Threshold voltage (V)
        "KP": 2e-5,      # Transconductance parameter (A/V^2)
        "LAMBDA": 0.0,   # Channel-length modulation (1/V)
        "W": 10e-6,      # Channel width (m)
        "L": 1e-6,       # Channel length (m)
        "RD": 0.0,       # Drain resistance
        "RS": 0.0,       # Source resistance
        "CBD": 0.0,      # Drain junction capacitance
        "CBS": 0.0,      # Source junction capacitance
        "TOX": 1e-7,     # Oxide thickness
        "GMIN": 1e-12,
    }

    def __init__(self, name: str, nodes: list[int], value: float = 0.0,
                 params: Optional[dict[str, float]] = None,
                 polarity: str = "NMOS"):
        """
        Args:
            nodes: [drain, gate, source, body] (body optional, defaults to source)
            polarity: "NMOS" or "PMOS"
        """
        merged = {**self.DEFAULT_PARAMS, **(params or {})}
        super().__init__(name, nodes, value, merged)
        self.polarity = polarity
        self._sign = 1.0 if polarity == "NMOS" else -1.0

    def compute_current(self, vgs: float, vds: float) -> float:
        """Compute drain current Id."""
        s = self._sign
        vgs_int = s * vgs
        vds_int = s * vds

        Vth = self.params.get("VTO")
        Kp = self.params.get("KP")
        Lambda = self.params.get("LAMBDA")
        W = self.params.get("W")
        L = self.params.get("L")
        gmin = self.params.get("GMIN")

        beta = Kp * W / L
        vov = vgs_int - Vth  # Overdrive voltage

        if vov <= 0:
            # Cutoff
            Id = 0.0
        elif vds_int < vov:
            # Linear/triode
            Id = beta * (vov * vds_int - vds_int**2 / 2) * (1 + Lambda * vds_int)
        else:
            # Saturation
            Id = beta / 2 * vov**2 * (1 + Lambda * vds_int)

        return s * Id + gmin * vds

    def compute_conductances(self, vgs: float, vds: float) -> tuple[float, float]:
        """Compute gm (transconductance) and gds (output conductance)."""
        s = self._sign
        vgs_int = s * vgs
        vds_int = s * vds

        Vth = self.params.get("VTO")
        Kp = self.params.get("KP")
        Lambda = self.params.get("LAMBDA")
        W = self.params.get("W")
        L = self.params.get("L")
        gmin = self.params.get("GMIN")

        beta = Kp * W / L
        vov = vgs_int - Vth

        if vov <= 0:
            gm = 0.0
            gds = gmin
        elif vds_int < vov:
            gm = beta * vds_int * (1 + Lambda * vds_int)
            gds = beta * (vov - vds_int) * (1 + Lambda * vds_int) + \
                  beta * (vov * vds_int - vds_int**2/2) * Lambda + gmin
        else:
            gm = beta * vov * (1 + Lambda * vds_int)
            gds = beta / 2 * vov**2 * Lambda + gmin

        return gm, gds

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        pass  # Nonlinear

    def stamp_linearized(self, matrix, rhs: NDArray,
                          node_map: dict[int, int],
                          voltages: dict[int, float]) -> None:
        """Stamp linearized MOSFET for NR iteration."""
        nd, ng, ns = self.nodes[0], self.nodes[1], self.nodes[2]
        vd = voltages.get(nd, 0.0)
        vg = voltages.get(ng, 0.0)
        vs = voltages.get(ns, 0.0)

        vgs = vg - vs
        vds = vd - vs

        gm, gds = self.compute_conductances(vgs, vds)
        Id = self.compute_current(vgs, vds)

        id_d = self._node_idx(nd, node_map)
        id_g = self._node_idx(ng, node_map)
        id_s = self._node_idx(ns, node_map)

        # gds: drain-source conductance
        if id_d is not None:
            matrix.add(id_d, id_d, gds)
        if id_s is not None:
            matrix.add(id_s, id_s, gds)
        if id_d is not None and id_s is not None:
            matrix.add(id_d, id_s, -gds)
            matrix.add(id_s, id_d, -gds)

        # gm: transconductance (controlled by Vgs)
        if id_d is not None and id_g is not None:
            matrix.add(id_d, id_g, gm)
        if id_d is not None and id_s is not None:
            matrix.add(id_d, id_s, matrix.get(id_d, id_s) - gm if id_s is not None else 0)
        if id_s is not None and id_g is not None:
            matrix.add(id_s, id_g, -gm)
        if id_s is not None:
            matrix.add(id_s, id_s, matrix.get(id_s, id_s) + 0)  # Already handled

        # Current source equivalent
        i_eq = Id - gm * vgs - gds * vds
        if id_d is not None:
            rhs[id_d] -= i_eq
        if id_s is not None:
            rhs[id_s] += i_eq

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        nd, ng, ns = self.nodes[0], self.nodes[1], self.nodes[2]
        vd = voltages.get(nd, 0.0)
        vg = voltages.get(ng, 0.0)
        vs = voltages.get(ns, 0.0)
        vgs = vg - vs
        vds = vd - vs
        Id = self.compute_current(vgs, vds)
        region = "cutoff" if vgs - self.params.get("VTO") <= 0 else \
                 "linear" if vds < vgs - self.params.get("VTO") else "saturation"
        return {"Id": Id, "Vgs": vgs, "Vds": vds, "region": region}
