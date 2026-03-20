"""Transient Analysis Engine.

Performs time-domain simulation of a circuit from t=0 to tstop:
  1. Find DC operating point (initial conditions)
  2. Time-stepping loop:
     a. Update time-dependent sources
     b. Build companion models for C and L
     c. Stamp MNA matrix and solve via Newton-Raphson
     d. Adaptive timestep control (LTE + breakpoints)
  3. Return node voltages vs. time

Reference: SRD REQ-SIM-003, SPICE Transient Analysis
"""

from __future__ import annotations

import sys
import os
import numpy as np
from numpy.typing import NDArray
from dataclasses import dataclass, field
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from core.math_engine.sparse_matrix import SparseMatrix
from core.engine.mna_solver import MNASolver, MNAComponent
from core.engine.newton_raphson import NRSolver, NRResult
from core.engine.integration import get_integration_method, IntegrationMethod
from core.engine.timestep import AdaptiveTimestepController
from core.options import SimulatorOptions


@dataclass
class TimeSeriesResult:
    """Result of transient analysis."""
    time: list[float]                         # Time points
    node_voltages: dict[int, list[float]]     # node -> [voltage at each time]
    branch_currents: dict[str, list[float]]   # source_name -> [current at each time]
    accepted_steps: int = 0
    rejected_steps: int = 0
    method: str = "transient"

    def voltage(self, node: int) -> NDArray:
        """Get voltage waveform for a node as numpy array."""
        return np.array(self.node_voltages.get(node, []))

    def current(self, source: str) -> NDArray:
        """Get current waveform for a source as numpy array."""
        return np.array(self.branch_currents.get(source, []))

    @property
    def time_array(self) -> NDArray:
        return np.array(self.time)


@dataclass
class CircuitElement:
    """A circuit element for transient analysis."""
    name: str
    element_type: str       # 'R', 'C', 'L', 'V', 'I'
    nodes: list[int]
    value: float
    source_type: str = "DC"
    source_params: Optional[dict] = None

    # Transient history state for reactive elements
    v_prev: float = 0.0     # Previous voltage across element
    v_prev2: float = 0.0    # Two steps ago
    i_prev: float = 0.0     # Previous current through element
    i_prev2: float = 0.0    # Two steps ago


class TransientAnalysis:
    """Transient (time-domain) analysis engine.

    Simulates a circuit in the time domain using:
    - MNA formulation for the linear network
    - Companion models for capacitors and inductors
    - Newton-Raphson iteration for nonlinear convergence
    - Adaptive timestep control with LTE estimation

    Usage:
        ta = TransientAnalysis(options)
        ta.add_element(CircuitElement('V1', 'V', [1, 0], 5.0, 'PULSE', {...}))
        ta.add_element(CircuitElement('R1', 'R', [1, 2], 1000.0))
        ta.add_element(CircuitElement('C1', 'C', [2, 0], 1e-6))
        result = ta.run(tstep=1e-6, tstop=5e-3)
    """

    def __init__(self, options: Optional[SimulatorOptions] = None):
        self.options = options or SimulatorOptions()
        self.elements: list[CircuitElement] = []
        self._integration = get_integration_method(self.options.method)

    def add_element(self, elem: CircuitElement) -> None:
        """Add a circuit element."""
        self.elements.append(elem)

    def run(
        self,
        tstep: float,
        tstop: float,
        tstart: float = 0.0,
        dtmax: float = 0.0,
    ) -> TimeSeriesResult:
        """Run transient analysis.

        Args:
            tstep: Suggested output/internal timestep.
            tstop: Simulation end time.
            tstart: Start time for output recording (sim always starts at t=0).
            dtmax: Maximum internal timestep (0 = auto).

        Returns:
            TimeSeriesResult with time-domain waveforms.
        """
        # Collect all nodes
        all_nodes: set[int] = set()
        voltage_sources: list[CircuitElement] = []
        for elem in self.elements:
            for n in elem.nodes:
                if n != 0:
                    all_nodes.add(n)
            if elem.element_type == 'V':
                voltage_sources.append(elem)

        sorted_nodes = sorted(all_nodes)
        node_map = {node: idx for idx, node in enumerate(sorted_nodes)}
        n_nodes = len(sorted_nodes)

        # Assign voltage source branch indices
        vs_map: dict[str, int] = {}
        for i, vs in enumerate(voltage_sources):
            vs_map[vs.name] = n_nodes + i
        size = n_nodes + len(voltage_sources)

        # Collect source breakpoints for timestep controller
        breakpoints = self._collect_breakpoints(tstart, tstop)

        # Initialize timestep controller
        ts_ctrl = AdaptiveTimestepController(
            tstep=tstep,
            tstop=tstop,
            tstart=tstart,
            dtmax=dtmax,
            reltol=self.options.reltol,
            trtol=self.options.trtol,
            breakpoints=breakpoints,
        )

        # --- Step 1: DC Operating Point ---
        dc_solution = self._find_dc_op(node_map, vs_map, size)

        # Initialize reactive element history from DC OP
        self._init_reactive_history(dc_solution, node_map)

        # --- Step 2: Time-stepping loop ---
        t = 0.0
        h = ts_ctrl.initial_timestep()

        # Solution history for LTE
        x_prev2: Optional[list[float]] = None
        x_prev: list[float] = list(dc_solution)
        x_current: list[float] = list(dc_solution)
        solution = dc_solution.copy()

        # Result storage
        times: list[float] = [0.0]
        node_volts: dict[int, list[float]] = {n: [dc_solution[node_map[n]]] for n in sorted_nodes}
        node_volts[0] = [0.0]
        branch_currs: dict[str, list[float]] = {
            name: [dc_solution[idx]] for name, idx in vs_map.items()
        }

        accepted = 0
        rejected = 0
        use_gear_history = False  # Need 2 steps before Gear-2 has full history

        max_total_steps = int(tstop / (ts_ctrl.dtmin * 1e3)) + 100000
        step_count = 0

        # Optimization: detect linear circuits (no nonlinear devices)
        is_linear = not any(
            e.element_type in ('D', 'Q', 'M', 'B')
            for e in self.elements
        )

        # LU factorization cache for linear circuits with constant timestep
        _cached_lu = None
        _cached_h = None

        while t < tstop - ts_ctrl.dtmin * 0.1:
            step_count += 1
            if step_count > max_total_steps:
                break  # Safety limit

            t_next = t + h

            if is_linear:
                # Fast path: linear circuit — direct solve, no NR iteration
                matrix, rhs = self._build_transient_system(
                    solution, t_next, h, node_map, vs_map, size, use_gear_history
                )

                # Cache LU factorization when timestep doesn't change
                if _cached_lu is not None and h == _cached_h:
                    try:
                        new_solution = _cached_lu.solve(rhs)
                        converged = True
                    except Exception:
                        converged = False
                        new_solution = solution
                else:
                    try:
                        csr = matrix.to_csr().tocsc()
                        from scipy.sparse.linalg import splu
                        _cached_lu = splu(csr)
                        _cached_h = h
                        new_solution = _cached_lu.solve(rhs)
                        converged = True
                    except Exception:
                        converged = False
                        new_solution = solution
                        _cached_lu = None
                        _cached_h = None

                if converged:
                    accepted += 1
                    solution = new_solution

                    voltages = {0: 0.0}
                    for node, idx in node_map.items():
                        voltages[node] = float(solution[idx])
                    self._update_reactive_history(voltages, h)

                    x_prev2 = x_prev
                    x_prev = x_current
                    x_current = list(solution)
                    t = t_next

                    if accepted >= 2 and self._integration.name == "gear":
                        use_gear_history = True

                    if t >= tstart:
                        times.append(t)
                        for node in sorted_nodes:
                            node_volts[node].append(float(solution[node_map[node]]))
                        node_volts[0].append(0.0)
                        for name, idx in vs_map.items():
                            branch_currs[name].append(float(solution[idx]))

                    h = ts_ctrl.next_timestep(
                        t, h, x_current, x_prev, x_prev2, converged=True
                    )
                else:
                    rejected += 1
                    _cached_lu = None
                    _cached_h = None
                    h = ts_ctrl.halve_timestep(h)
                    if h < ts_ctrl.dtmin:
                        break
            else:
                # Nonlinear path: use Newton-Raphson iteration
                def matrix_builder(v, _t=t_next, _h=h):
                    return self._build_transient_system(
                        v, _t, _h, node_map, vs_map, size, use_gear_history
                    )

                nr_solver = NRSolver(self.options)
                nr_result = nr_solver.solve(
                    matrix_builder,
                    size,
                    initial_guess=solution,
                    is_transient=True,
                )

                if nr_result.converged:
                    accepted += 1
                    solution = nr_result.solution

                    voltages = {0: 0.0}
                    for node, idx in node_map.items():
                        voltages[node] = float(solution[idx])
                    self._update_reactive_history(voltages, h)

                    x_prev2 = x_prev
                    x_prev = x_current
                    x_current = list(solution)
                    t = t_next

                    if accepted >= 2 and self._integration.name == "gear":
                        use_gear_history = True

                    if t >= tstart:
                        times.append(t)
                        for node in sorted_nodes:
                            node_volts[node].append(float(solution[node_map[node]]))
                        node_volts[0].append(0.0)
                        for name, idx in vs_map.items():
                            branch_currs[name].append(float(solution[idx]))

                    h = ts_ctrl.next_timestep(
                        t, h, x_current, x_prev, x_prev2, converged=True
                    )
                else:
                    rejected += 1
                    h = ts_ctrl.halve_timestep(h)
                    if h < ts_ctrl.dtmin:
                        break

        return TimeSeriesResult(
            time=times,
            node_voltages=node_volts,
            branch_currents=branch_currs,
            accepted_steps=accepted,
            rejected_steps=rejected,
        )

    def _find_dc_op(
        self,
        node_map: dict[int, int],
        vs_map: dict[str, int],
        size: int,
    ) -> NDArray:
        """Find DC operating point for initial conditions.

        Capacitors are open circuits (no stamp), inductors are short circuits
        (voltage source V=0).
        """
        solver = MNASolver()

        # Track which inductors get branch variables
        inductor_vs: dict[str, int] = {}
        extra_vs_count = 0

        for elem in self.elements:
            if elem.element_type == 'R':
                solver.add_component(MNAComponent(
                    elem.name, "R", elem.nodes, elem.value
                ))
            elif elem.element_type == 'V':
                solver.add_component(MNAComponent(
                    elem.name, "V", elem.nodes, elem.value
                ))
            elif elem.element_type == 'I':
                solver.add_component(MNAComponent(
                    elem.name, "I", elem.nodes, elem.value
                ))
            elif elem.element_type == 'L':
                # Inductor at DC is a short: model as V=0 voltage source
                solver.add_component(MNAComponent(
                    elem.name, "V", elem.nodes, 0.0
                ))
            elif elem.element_type == 'C':
                # Capacitor at DC is open: add a very large resistance to
                # prevent floating nodes
                solver.add_component(MNAComponent(
                    f"{elem.name}_gmin", "R", elem.nodes, 1.0 / self.options.gmin
                ))

        solver.build()
        dc_result = solver.solve()

        # Map DC result to our solution vector
        solution = np.zeros(size)
        inv_node_map = {v: k for k, v in node_map.items()}
        for idx in range(len(node_map)):
            node = inv_node_map[idx]
            solution[idx] = dc_result.node_voltages.get(node, 0.0)
        for name, idx in vs_map.items():
            solution[idx] = dc_result.branch_currents.get(name, 0.0)

        return solution

    def _build_transient_system(
        self,
        v: NDArray,
        t: float,
        h: float,
        node_map: dict[int, int],
        vs_map: dict[str, int],
        size: int,
        use_gear_history: bool,
    ) -> tuple[SparseMatrix, NDArray]:
        """Build the MNA matrix and RHS for a transient timepoint.

        Stamps:
        - Resistors: standard conductance stamp
        - Voltage sources: standard VS stamp with time-dependent value
        - Current sources: time-dependent current into RHS
        - Capacitors: companion model (G_eq + I_history)
        - Inductors: companion model (G_eq + I_history)
        """
        matrix = SparseMatrix(size)
        rhs = np.zeros(size)

        for elem in self.elements:
            if elem.element_type == 'R':
                self._stamp_resistor(matrix, elem, node_map)
            elif elem.element_type == 'V':
                self._stamp_voltage_source_transient(matrix, rhs, elem, node_map, vs_map, t)
            elif elem.element_type == 'I':
                self._stamp_current_source_transient(rhs, elem, node_map, t)
            elif elem.element_type == 'C':
                self._stamp_capacitor_companion(matrix, rhs, elem, node_map, h, use_gear_history)
            elif elem.element_type == 'L':
                self._stamp_inductor_companion(matrix, rhs, elem, node_map, h, use_gear_history)

        return matrix, rhs

    def _stamp_resistor(self, matrix: SparseMatrix, elem: CircuitElement,
                        node_map: dict[int, int]) -> None:
        """Stamp a resistor conductance."""
        g = 1.0 / elem.value if elem.value != 0 else 1e15
        n1, n2 = elem.nodes[0], elem.nodes[1]
        i = node_map.get(n1) if n1 != 0 else None
        j = node_map.get(n2) if n2 != 0 else None
        if i is not None:
            matrix.add(i, i, g)
        if j is not None:
            matrix.add(j, j, g)
        if i is not None and j is not None:
            matrix.add(i, j, -g)
            matrix.add(j, i, -g)

    def _stamp_voltage_source_transient(
        self, matrix: SparseMatrix, rhs: NDArray,
        elem: CircuitElement, node_map: dict[int, int],
        vs_map: dict[str, int], t: float,
    ) -> None:
        """Stamp a voltage source with time-dependent value."""
        n1, n2 = elem.nodes[0], elem.nodes[1]
        k = vs_map[elem.name]
        i = node_map.get(n1) if n1 != 0 else None
        j = node_map.get(n2) if n2 != 0 else None

        if i is not None:
            matrix.add(i, k, 1.0)
            matrix.add(k, i, 1.0)
        if j is not None:
            matrix.add(j, k, -1.0)
            matrix.add(k, j, -1.0)

        rhs[k] = self._source_value_at(elem, t)

    def _stamp_current_source_transient(
        self, rhs: NDArray, elem: CircuitElement,
        node_map: dict[int, int], t: float,
    ) -> None:
        """Stamp a current source with time-dependent value."""
        current = self._source_value_at(elem, t)
        n1, n2 = elem.nodes[0], elem.nodes[1]
        i = node_map.get(n1) if n1 != 0 else None
        j = node_map.get(n2) if n2 != 0 else None
        if i is not None:
            rhs[i] -= current
        if j is not None:
            rhs[j] += current

    def _stamp_capacitor_companion(
        self, matrix: SparseMatrix, rhs: NDArray,
        elem: CircuitElement, node_map: dict[int, int],
        h: float, use_gear: bool,
    ) -> None:
        """Stamp capacitor companion model."""
        C = elem.value
        if use_gear and self._integration.name == "gear":
            companion = self._integration.capacitor_companion(
                C, h, elem.v_prev, elem.i_prev, elem.v_prev2
            )
        else:
            # Use trapezoidal (or trap fallback for gear first step)
            g_eq = 2.0 * C / h
            i_eq = g_eq * elem.v_prev + elem.i_prev
            companion = type('CM', (), {'g_eq': g_eq, 'i_eq': i_eq})()

        g_eq = companion.g_eq
        i_eq = companion.i_eq

        n1, n2 = elem.nodes[0], elem.nodes[1]
        i = node_map.get(n1) if n1 != 0 else None
        j = node_map.get(n2) if n2 != 0 else None

        # Stamp equivalent conductance
        if i is not None:
            matrix.add(i, i, g_eq)
        if j is not None:
            matrix.add(j, j, g_eq)
        if i is not None and j is not None:
            matrix.add(i, j, -g_eq)
            matrix.add(j, i, -g_eq)

        # Stamp history current source
        # i_eq flows into the positive node
        if i is not None:
            rhs[i] += i_eq
        if j is not None:
            rhs[j] -= i_eq

    def _stamp_inductor_companion(
        self, matrix: SparseMatrix, rhs: NDArray,
        elem: CircuitElement, node_map: dict[int, int],
        h: float, use_gear: bool,
    ) -> None:
        """Stamp inductor companion model.

        Inductor: V = L * dI/dt
        Trapezoidal companion: G_eq = h/(2L), I_eq = I(n) + G_eq*V(n)
        The companion is a conductance g_eq in parallel with current source i_eq.
        """
        L = elem.value
        if use_gear and self._integration.name == "gear":
            companion = self._integration.inductor_companion(
                L, h, elem.i_prev, elem.v_prev, elem.i_prev2
            )
        else:
            g_eq = h / (2.0 * L)
            i_eq = elem.i_prev + g_eq * elem.v_prev
            companion = type('CM', (), {'g_eq': g_eq, 'i_eq': i_eq})()

        g_eq = companion.g_eq
        i_eq = companion.i_eq

        n1, n2 = elem.nodes[0], elem.nodes[1]
        i = node_map.get(n1) if n1 != 0 else None
        j = node_map.get(n2) if n2 != 0 else None

        # Stamp equivalent conductance
        if i is not None:
            matrix.add(i, i, g_eq)
        if j is not None:
            matrix.add(j, j, g_eq)
        if i is not None and j is not None:
            matrix.add(i, j, -g_eq)
            matrix.add(j, i, -g_eq)

        # Stamp history current source: i_eq flows from n1 to n2
        # Current leaves n1 (subtract) and enters n2 (add)
        if i is not None:
            rhs[i] -= i_eq
        if j is not None:
            rhs[j] += i_eq

    def _source_value_at(self, elem: CircuitElement, t: float) -> float:
        """Compute the value of a source element at time t."""
        st = (elem.source_type or "DC").upper()

        if st == "DC":
            return elem.value

        elif st == "PULSE":
            sp = elem.source_params or {}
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

        elif st == "SINE":
            sp = elem.source_params or {}
            voff = sp.get("Voff", 0.0)
            vamp = sp.get("Vamp", elem.value)
            freq = sp.get("Freq", 1000.0)
            td = sp.get("Td", 0.0)
            theta = sp.get("Theta", 0.0)
            phi = sp.get("Phi", 0.0)
            if t < td:
                return voff + vamp * np.sin(np.radians(phi))
            dt = t - td
            return voff + vamp * np.exp(-theta * dt) * np.sin(
                2 * np.pi * freq * dt + np.radians(phi)
            )

        elif st == "PWL":
            sp = elem.source_params or {}
            points = sp.get("points", [(0, 0)])
            times_arr = [p[0] for p in points]
            values_arr = [p[1] for p in points]
            return float(np.interp(t, times_arr, values_arr))

        elif st == "STEP":
            # Simple step source: value jumps from 0 to elem.value at t=0+
            sp = elem.source_params or {}
            td = sp.get("Td", 0.0)
            if t < td:
                return 0.0
            return elem.value

        return elem.value

    def _init_reactive_history(self, dc_solution: NDArray,
                                node_map: dict[int, int]) -> None:
        """Initialize capacitor/inductor history from DC operating point."""
        for elem in self.elements:
            if elem.element_type == 'C':
                v1 = dc_solution[node_map[elem.nodes[0]]] if elem.nodes[0] != 0 else 0.0
                v2 = dc_solution[node_map[elem.nodes[1]]] if elem.nodes[1] != 0 else 0.0
                v_across = v1 - v2
                elem.v_prev = v_across
                elem.v_prev2 = v_across
                elem.i_prev = 0.0  # DC steady state: no current through cap
                elem.i_prev2 = 0.0
            elif elem.element_type == 'L':
                v1 = dc_solution[node_map[elem.nodes[0]]] if elem.nodes[0] != 0 else 0.0
                v2 = dc_solution[node_map[elem.nodes[1]]] if elem.nodes[1] != 0 else 0.0
                elem.v_prev = v1 - v2
                elem.v_prev2 = v1 - v2
                # At DC, inductor is short: current is determined by circuit
                # For now, assume 0 (correct for many circuits)
                elem.i_prev = 0.0
                elem.i_prev2 = 0.0

    def _update_reactive_history(self, voltages: dict[int, float],
                                  h: float) -> None:
        """Update capacitor/inductor history after a successful timestep."""
        for elem in self.elements:
            if elem.element_type == 'C':
                v1 = voltages.get(elem.nodes[0], 0.0)
                v2 = voltages.get(elem.nodes[1], 0.0)
                v_across = v1 - v2
                # Update current: I = C * dV/dt approximated by trapezoidal
                # I(n+1) = 2C/h * (V(n+1) - V(n)) - I(n)
                i_new = 2.0 * elem.value / h * (v_across - elem.v_prev) - elem.i_prev
                elem.i_prev2 = elem.i_prev
                elem.v_prev2 = elem.v_prev
                elem.i_prev = i_new
                elem.v_prev = v_across
            elif elem.element_type == 'L':
                v1 = voltages.get(elem.nodes[0], 0.0)
                v2 = voltages.get(elem.nodes[1], 0.0)
                v_across = v1 - v2
                # Update current: I(n+1) = I(n) + h/(2L) * (V(n+1) + V(n))
                i_new = elem.i_prev + h / (2.0 * elem.value) * (v_across + elem.v_prev)
                elem.i_prev2 = elem.i_prev
                elem.v_prev2 = elem.v_prev
                elem.i_prev = i_new
                elem.v_prev = v_across

    def _collect_breakpoints(self, tstart: float, tstop: float) -> list[float]:
        """Collect all source breakpoints for timestep control."""
        breakpoints = []
        for elem in self.elements:
            if elem.element_type in ('V', 'I'):
                st = (elem.source_type or "DC").upper()
                sp = elem.source_params or {}

                if st == "PULSE":
                    td = sp.get("Td", 0.0)
                    tr = sp.get("Tr", 1e-9)
                    tf = sp.get("Tf", 1e-9)
                    ton = sp.get("Ton", 0.5e-3)
                    tper = sp.get("Tper", 1e-3)
                    t = td
                    while t <= tstop:
                        for bp in [t, t + tr, t + tr + ton, t + tr + ton + tf]:
                            if tstart <= bp <= tstop:
                                breakpoints.append(bp)
                        t += tper

                elif st == "PWL":
                    points = sp.get("points", [])
                    for p in points:
                        if tstart <= p[0] <= tstop:
                            breakpoints.append(p[0])

        return sorted(set(breakpoints))
