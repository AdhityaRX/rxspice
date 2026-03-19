"""Voltage and Current Source Models — All 9 types.

DC, SINE, PULSE, EXP, SFFM, PWL, NOISE, CHIRP, ARB

Reference: SRD Section 4.3, Table 4
"""

from __future__ import annotations
import numpy as np
from numpy.typing import NDArray
from typing import Optional, Sequence
from core.models.base_model import BaseModel
from core.math_engine.interpolation import pwl_interpolate


class VoltageSource(BaseModel):
    """Independent voltage source with all source types."""

    def __init__(self, name: str, nodes: list[int], value: float = 0.0,
                 params: Optional[dict[str, float]] = None,
                 source_type: str = "DC",
                 source_params: Optional[dict] = None):
        super().__init__(name, nodes, value, params)
        self.source_type = source_type.upper()
        self.source_params = source_params or {}
        self._dc_value = value

    def voltage_at(self, t: float) -> float:
        """Compute source voltage at time t."""
        st = self.source_type

        if st == "DC":
            return self._dc_value

        elif st == "SINE":
            sp = self.source_params
            voff = sp.get("Voff", 0.0)
            vamp = sp.get("Vamp", self._dc_value)
            freq = sp.get("Freq", 1000.0)
            td = sp.get("Td", 0.0)
            theta = sp.get("Theta", 0.0)
            phi = sp.get("Phi", 0.0)

            if t < td:
                return voff + vamp * np.sin(np.radians(phi))
            dt = t - td
            return voff + vamp * np.exp(-theta * dt) * np.sin(2 * np.pi * freq * dt + np.radians(phi))

        elif st == "PULSE":
            sp = self.source_params
            v1 = sp.get("V1", 0.0)
            v2 = sp.get("V2", 1.0)
            td = sp.get("Td", 0.0)
            tr = sp.get("Tr", 1e-9)
            tf = sp.get("Tf", 1e-9)
            ton = sp.get("Ton", 0.5e-3)
            tper = sp.get("Tper", 1e-3)

            if t < td:
                return v1
            t_rel = (t - td) % tper
            if t_rel < tr:
                return v1 + (v2 - v1) * t_rel / tr
            elif t_rel < tr + ton:
                return v2
            elif t_rel < tr + ton + tf:
                return v2 + (v1 - v2) * (t_rel - tr - ton) / tf
            else:
                return v1

        elif st == "EXP":
            sp = self.source_params
            v1 = sp.get("V1", 0.0)
            v2 = sp.get("V2", 1.0)
            td1 = sp.get("Td1", 0.0)
            tau1 = sp.get("Tau1", 1e-3)
            td2 = sp.get("Td2", td1 + 5 * tau1)
            tau2 = sp.get("Tau2", 1e-3)

            if t < td1:
                return v1
            elif t < td2:
                return v1 + (v2 - v1) * (1 - np.exp(-(t - td1) / tau1))
            else:
                return v1 + (v2 - v1) * (1 - np.exp(-(t - td1) / tau1)) + \
                       (v1 - v2) * (1 - np.exp(-(t - td2) / tau2))

        elif st == "SFFM":
            sp = self.source_params
            voff = sp.get("Voff", 0.0)
            vamp = sp.get("Vamp", 1.0)
            fc = sp.get("Fc", 1000.0)
            mdi = sp.get("MDI", 1.0)
            fs = sp.get("Fs", 100.0)
            return voff + vamp * np.sin(2 * np.pi * fc * t + mdi * np.sin(2 * np.pi * fs * t))

        elif st == "PWL":
            points = self.source_params.get("points", [(0, 0)])
            return float(pwl_interpolate(points, t))

        elif st == "NOISE":
            sp = self.source_params
            vamp = sp.get("Vamp", 1e-3)
            seed = int(sp.get("Seed", 0))
            rng = np.random.default_rng(seed + int(t * 1e9) % (2**31))
            return float(vamp * rng.standard_normal())

        elif st == "CHIRP":
            sp = self.source_params
            vamp = sp.get("Vamp", 1.0)
            fstart = sp.get("Fstart", 100.0)
            fstop = sp.get("Fstop", 10000.0)
            T = sp.get("T", 1e-3)
            k = (fstop - fstart) / T
            return vamp * np.sin(2 * np.pi * (fstart * t + k * t**2 / 2))

        elif st == "ARB":
            expr = self.source_params.get("expression", "0")
            try:
                return float(eval(expr, {"t": t, "time": t, "np": np,
                                          "sin": np.sin, "cos": np.cos,
                                          "exp": np.exp, "pi": np.pi}))
            except Exception:
                return 0.0

        return self._dc_value

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        """Stamp voltage source for DC."""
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

        rhs[k] = self._dc_value

    def stamp_transient(self, matrix, rhs: NDArray, node_map: dict[int, int],
                         vs_index: int, t: float) -> None:
        """Stamp voltage source at time t during transient."""
        n1 = self._node_idx(self.nodes[0], node_map)
        n2 = self._node_idx(self.nodes[1], node_map)
        k = vs_index

        if n1 is not None:
            matrix.add(n1, k, 1.0)
            matrix.add(k, n1, 1.0)
        if n2 is not None:
            matrix.add(n2, k, -1.0)
            matrix.add(k, n2, -1.0)

        rhs[k] = self.voltage_at(t)

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        v1 = voltages.get(self.nodes[0], 0.0)
        v2 = voltages.get(self.nodes[1], 0.0)
        return {"voltage": v1 - v2}

    def get_breakpoints(self, tstart: float, tstop: float) -> list[float]:
        """Return breakpoint times for timestep control."""
        if self.source_type == "PULSE":
            sp = self.source_params
            td = sp.get("Td", 0.0)
            tr = sp.get("Tr", 1e-9)
            tf = sp.get("Tf", 1e-9)
            ton = sp.get("Ton", 0.5e-3)
            tper = sp.get("Tper", 1e-3)

            breakpoints = []
            t = td
            while t <= tstop:
                breakpoints.extend([t, t + tr, t + tr + ton, t + tr + ton + tf])
                t += tper
            return [bp for bp in breakpoints if tstart <= bp <= tstop]

        elif self.source_type == "PWL":
            points = self.source_params.get("points", [])
            return [p[0] for p in points if tstart <= p[0] <= tstop]

        return []


class CurrentSource(BaseModel):
    """Independent current source (mirrors VoltageSource interface)."""

    def __init__(self, name: str, nodes: list[int], value: float = 0.0,
                 params: Optional[dict[str, float]] = None,
                 source_type: str = "DC",
                 source_params: Optional[dict] = None):
        super().__init__(name, nodes, value, params)
        self._vsrc = VoltageSource(name, nodes, value, params, source_type, source_params)
        self._dc_value = value

    def current_at(self, t: float) -> float:
        """Compute source current at time t (reuses voltage source waveforms)."""
        return self._vsrc.voltage_at(t)

    def stamp(self, matrix, rhs: NDArray, node_map: dict[int, int],
              vs_index: Optional[int] = None) -> None:
        i = self._node_idx(self.nodes[0], node_map)
        j = self._node_idx(self.nodes[1], node_map)
        current = self._dc_value
        if i is not None:
            rhs[i] -= current
        if j is not None:
            rhs[j] += current

    def evaluate(self, voltages: dict[int, float]) -> dict[str, float]:
        return {"current": self._dc_value}
