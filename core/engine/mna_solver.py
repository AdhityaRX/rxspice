"""Modified Nodal Analysis (MNA) Solver.

Converts a circuit into a system of linear equations:
    [G B] [v]   [s]
    [C D] [i] = [e]

Where:
- G: Conductance matrix (N x N)
- B, C: Voltage source coupling matrices
- D: Dependent source matrix
- v: Node voltage vector, i: Branch current vector
- s: Current source vector, e: Voltage source vector

Ground node (0) is never included in the matrix.

Reference: SRD REQ-SIM-001, LTspice Survey Section 3.3
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from typing import Optional, Any
from dataclasses import dataclass, field

from core.math_engine.sparse_matrix import SparseMatrix


@dataclass
class MNAComponent:
    """A component in the circuit for MNA stamping."""
    name: str
    comp_type: str  # R, C, L, V, I, VCVS, VCCS, CCVS, CCCS
    nodes: list[int]  # Node numbers (0 = ground)
    value: float = 0.0
    params: dict = field(default_factory=dict)


@dataclass
class MNAResult:
    """Result of MNA solution."""
    node_voltages: dict[int, float]  # node_number -> voltage
    branch_currents: dict[str, float]  # source_name -> current
    raw_solution: NDArray  # Full solution vector [v; i]


class MNASolver:
    """Modified Nodal Analysis engine.

    Builds and solves the MNA matrix system for a circuit.
    """

    def __init__(self, dtype: type = float):
        self.dtype = dtype
        self._nodes: set[int] = set()
        self._components: list[MNAComponent] = []
        self._voltage_sources: list[MNAComponent] = []
        self._node_map: dict[int, int] = {}  # circuit_node -> matrix_index
        self._vs_map: dict[str, int] = {}  # vs_name -> branch_index
        self._size: int = 0
        self._matrix: Optional[SparseMatrix] = None
        self._rhs: Optional[NDArray] = None

    def add_component(self, comp: MNAComponent) -> None:
        """Add a component to the circuit."""
        self._components.append(comp)
        for node in comp.nodes:
            if node != 0:
                self._nodes.add(node)
        if comp.comp_type in ("V", "VCVS", "CCVS", "CCCS", "L_DC"):
            self._voltage_sources.append(comp)

    def _build_node_map(self) -> None:
        """Assign matrix indices to nodes. Ground (0) excluded."""
        sorted_nodes = sorted(self._nodes)
        self._node_map = {node: idx for idx, node in enumerate(sorted_nodes)}
        # Voltage source branch indices start after node voltages
        n_nodes = len(sorted_nodes)
        for idx, vs in enumerate(self._voltage_sources):
            self._vs_map[vs.name] = n_nodes + idx
        self._size = n_nodes + len(self._voltage_sources)

    def _node_idx(self, node: int) -> Optional[int]:
        """Get matrix index for a node. Returns None for ground."""
        if node == 0:
            return None
        return self._node_map.get(node)

    def _stamp_resistor(self, comp: MNAComponent) -> None:
        """Stamp resistor R between nodes i, j.
        G[i,i] += 1/R, G[j,j] += 1/R, G[i,j] -= 1/R, G[j,i] -= 1/R
        """
        n1, n2 = comp.nodes[0], comp.nodes[1]
        g = 1.0 / comp.value if comp.value != 0 else 1e15  # Short circuit protection
        i = self._node_idx(n1)
        j = self._node_idx(n2)

        if i is not None:
            self._matrix.add(i, i, g)
        if j is not None:
            self._matrix.add(j, j, g)
        if i is not None and j is not None:
            self._matrix.add(i, j, -g)
            self._matrix.add(j, i, -g)

    def _stamp_conductance(self, n1: int, n2: int, g: complex) -> None:
        """Stamp a conductance g between nodes n1 and n2."""
        i = self._node_idx(n1)
        j = self._node_idx(n2)

        if i is not None:
            self._matrix.add(i, i, g)
        if j is not None:
            self._matrix.add(j, j, g)
        if i is not None and j is not None:
            self._matrix.add(i, j, -g)
            self._matrix.add(j, i, -g)

    def _stamp_capacitor_ac(self, comp: MNAComponent, omega: float) -> None:
        """Stamp capacitor for AC: Y = j*w*C."""
        y = 1j * omega * comp.value
        n1, n2 = comp.nodes[0], comp.nodes[1]
        self._stamp_conductance(n1, n2, y)

    def _stamp_inductor_ac(self, comp: MNAComponent, omega: float) -> None:
        """Stamp inductor for AC: Y = 1/(j*w*L)."""
        if omega == 0:
            # DC: inductor is a short circuit — handled as voltage source
            return
        y = 1.0 / (1j * omega * comp.value)
        n1, n2 = comp.nodes[0], comp.nodes[1]
        self._stamp_conductance(n1, n2, y)

    def _stamp_voltage_source(self, comp: MNAComponent) -> None:
        """Stamp voltage source V between nodes i, j.
        Adds branch current variable k.
        B[i,k]=1, B[j,k]=-1, C[k,i]=1, C[k,j]=-1, e[k]=V
        """
        n1, n2 = comp.nodes[0], comp.nodes[1]
        k = self._vs_map[comp.name]
        i = self._node_idx(n1)
        j = self._node_idx(n2)

        if i is not None:
            self._matrix.add(i, k, 1.0)
            self._matrix.add(k, i, 1.0)
        if j is not None:
            self._matrix.add(j, k, -1.0)
            self._matrix.add(k, j, -1.0)

        self._rhs[k] = comp.value

    def _stamp_current_source(self, comp: MNAComponent) -> None:
        """Stamp current source I from node i to node j.
        s[i] -= I, s[j] += I
        """
        n1, n2 = comp.nodes[0], comp.nodes[1]
        i = self._node_idx(n1)
        j = self._node_idx(n2)

        if i is not None:
            self._rhs[i] -= comp.value
        if j is not None:
            self._rhs[j] += comp.value

    def _stamp_vcvs(self, comp: MNAComponent) -> None:
        """Stamp Voltage-Controlled Voltage Source (VCVS / E-source).
        E between nodes n+, n- controlled by nodes nc+, nc- with gain A.
        """
        n_pos, n_neg = comp.nodes[0], comp.nodes[1]
        nc_pos, nc_neg = comp.nodes[2], comp.nodes[3]
        gain = comp.value
        k = self._vs_map[comp.name]

        i_pos = self._node_idx(n_pos)
        i_neg = self._node_idx(n_neg)
        ic_pos = self._node_idx(nc_pos)
        ic_neg = self._node_idx(nc_neg)

        # Output voltage = gain * control voltage
        if i_pos is not None:
            self._matrix.add(i_pos, k, 1.0)
            self._matrix.add(k, i_pos, 1.0)
        if i_neg is not None:
            self._matrix.add(i_neg, k, -1.0)
            self._matrix.add(k, i_neg, -1.0)
        if ic_pos is not None:
            self._matrix.add(k, ic_pos, -gain)
        if ic_neg is not None:
            self._matrix.add(k, ic_neg, gain)

    def _stamp_vccs(self, comp: MNAComponent) -> None:
        """Stamp Voltage-Controlled Current Source (VCCS / G-source).
        I = gm * (Vc+ - Vc-)
        """
        n_pos, n_neg = comp.nodes[0], comp.nodes[1]
        nc_pos, nc_neg = comp.nodes[2], comp.nodes[3]
        gm = comp.value

        i_pos = self._node_idx(n_pos)
        i_neg = self._node_idx(n_neg)
        ic_pos = self._node_idx(nc_pos)
        ic_neg = self._node_idx(nc_neg)

        if i_pos is not None and ic_pos is not None:
            self._matrix.add(i_pos, ic_pos, gm)
        if i_pos is not None and ic_neg is not None:
            self._matrix.add(i_pos, ic_neg, -gm)
        if i_neg is not None and ic_pos is not None:
            self._matrix.add(i_neg, ic_pos, -gm)
        if i_neg is not None and ic_neg is not None:
            self._matrix.add(i_neg, ic_neg, gm)

    def _stamp_ccvs(self, comp: MNAComponent) -> None:
        """Stamp Current-Controlled Voltage Source (CCVS / H-source).
        V = rm * I_control
        Requires a branch current variable for the controlling source.
        """
        n_pos, n_neg = comp.nodes[0], comp.nodes[1]
        rm = comp.value
        k = self._vs_map[comp.name]
        ctrl_name = comp.params.get("control", "")
        ctrl_k = self._vs_map.get(ctrl_name)

        i_pos = self._node_idx(n_pos)
        i_neg = self._node_idx(n_neg)

        if i_pos is not None:
            self._matrix.add(i_pos, k, 1.0)
            self._matrix.add(k, i_pos, 1.0)
        if i_neg is not None:
            self._matrix.add(i_neg, k, -1.0)
            self._matrix.add(k, i_neg, -1.0)
        if ctrl_k is not None:
            self._matrix.add(k, ctrl_k, -rm)

    def _stamp_cccs(self, comp: MNAComponent) -> None:
        """Stamp Current-Controlled Current Source (CCCS / F-source).
        I_out = gain * I_control
        """
        n_pos, n_neg = comp.nodes[0], comp.nodes[1]
        gain = comp.value
        k = self._vs_map[comp.name]
        ctrl_name = comp.params.get("control", "")
        ctrl_k = self._vs_map.get(ctrl_name)

        i_pos = self._node_idx(n_pos)
        i_neg = self._node_idx(n_neg)

        # Add branch current variable for measurement
        if i_pos is not None:
            self._matrix.add(i_pos, k, 1.0)
            self._matrix.add(k, i_pos, 1.0)
        if i_neg is not None:
            self._matrix.add(i_neg, k, -1.0)
            self._matrix.add(k, i_neg, -1.0)
        if ctrl_k is not None:
            self._matrix.add(k, ctrl_k, -gain)

    def build(self, omega: float = 0.0) -> None:
        """Build the MNA matrix and RHS vector.

        Args:
            omega: Angular frequency for AC analysis (0 for DC).
        """
        self._build_node_map()
        self._matrix = SparseMatrix(self._size, dtype=self.dtype)
        self._rhs = np.zeros(self._size, dtype=self.dtype)

        for comp in self._components:
            if comp.comp_type == "R":
                self._stamp_resistor(comp)
            elif comp.comp_type == "V":
                self._stamp_voltage_source(comp)
            elif comp.comp_type == "I":
                self._stamp_current_source(comp)
            elif comp.comp_type == "C":
                if omega != 0:
                    self._stamp_capacitor_ac(comp, omega)
                # DC: capacitor is open circuit (no stamp needed)
            elif comp.comp_type == "L":
                if omega != 0:
                    self._stamp_inductor_ac(comp, omega)
                # DC: inductor needs special handling (short circuit)
            elif comp.comp_type == "VCVS":
                self._stamp_vcvs(comp)
            elif comp.comp_type == "VCCS":
                self._stamp_vccs(comp)
            elif comp.comp_type == "CCVS":
                self._stamp_ccvs(comp)
            elif comp.comp_type == "CCCS":
                self._stamp_cccs(comp)

    def solve(self) -> MNAResult:
        """Solve the MNA system and return results."""
        if self._matrix is None:
            raise RuntimeError("Must call build() before solve()")

        solution = self._matrix.solve(self._rhs)

        # Map solution back to node voltages and branch currents
        n_nodes = len(self._node_map)
        inv_node_map = {v: k for k, v in self._node_map.items()}

        node_voltages = {0: 0.0}  # Ground is always 0V
        for idx in range(n_nodes):
            node = inv_node_map[idx]
            node_voltages[node] = float(np.real(solution[idx]))

        branch_currents = {}
        for name, idx in self._vs_map.items():
            branch_currents[name] = float(np.real(solution[idx]))

        return MNAResult(
            node_voltages=node_voltages,
            branch_currents=branch_currents,
            raw_solution=solution,
        )

    def get_matrix(self) -> SparseMatrix:
        """Get the built MNA matrix."""
        if self._matrix is None:
            raise RuntimeError("Must call build() first")
        return self._matrix

    def get_rhs(self) -> NDArray:
        """Get the RHS vector."""
        if self._rhs is None:
            raise RuntimeError("Must call build() first")
        return self._rhs

    @property
    def num_nodes(self) -> int:
        """Number of non-ground nodes."""
        return len(self._node_map)

    @property
    def num_vsources(self) -> int:
        """Number of voltage sources (branch currents)."""
        return len(self._vs_map)

    @property
    def matrix_size(self) -> int:
        """Total MNA matrix size (N + M)."""
        return self._size

    def stamp_companion_resistor(self, n1: int, n2: int, g_eq: float) -> None:
        """Stamp a companion model equivalent conductance (for transient)."""
        self._stamp_conductance(n1, n2, g_eq)

    def stamp_companion_current(self, node: int, i_eq: float) -> None:
        """Stamp a companion model equivalent current source."""
        idx = self._node_idx(node)
        if idx is not None:
            self._rhs[idx] += i_eq

    def reset_matrix(self) -> None:
        """Reset matrix and RHS to zero (for re-stamping at new timepoint)."""
        if self._matrix is not None:
            self._matrix.reset()
        if self._rhs is not None:
            self._rhs[:] = 0.0
