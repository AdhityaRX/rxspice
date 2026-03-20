"""Cauer/Foster Thermal RC Network.

Models thermal behavior using resistor-capacitor networks.
Supports single-node and multi-node (junction -> case -> heatsink -> ambient) networks.
"""

import numpy as np
from typing import List, Optional, Dict, Tuple


class ThermalNode:
    """A node in a thermal RC network.

    Each node has a thermal resistance R_th (C/W) to the next node
    and a thermal capacitance C_th (J/C).

    Attributes:
        name: Human-readable node identifier (e.g., 'junction', 'case').
        R_th: Thermal resistance to the next node in the chain (C/W).
        C_th: Thermal capacitance at this node (J/C).
        temperature: Current temperature at this node (C).
        connections: List of (neighbor_node, R_th_between) tuples.
    """

    def __init__(self, name: str, R_th: float, C_th: float,
                 initial_temperature: float = 25.0):
        if R_th < 0:
            raise ValueError(f"Thermal resistance must be non-negative, got {R_th}")
        if C_th <= 0:
            raise ValueError(f"Thermal capacitance must be positive, got {C_th}")

        self.name = name
        self.R_th = R_th
        self.C_th = C_th
        self.temperature = initial_temperature
        self.connections: List[Tuple['ThermalNode', float]] = []

    def connect(self, other: 'ThermalNode', R_th: Optional[float] = None):
        """Connect this node to another node with thermal resistance R_th.

        If R_th is not specified, uses self.R_th as the resistance between nodes.
        """
        r = R_th if R_th is not None else self.R_th
        self.connections.append((other, r))
        other.connections.append((self, r))

    def __repr__(self):
        return (f"ThermalNode(name='{self.name}', R_th={self.R_th}, "
                f"C_th={self.C_th}, T={self.temperature:.2f}C)")


class ThermalNetwork:
    """Multi-node thermal RC network.

    Models heat flow from junction through case and heatsink to ambient.
    Solves the coupled differential equations:
        C_th_i * dT_i/dt = P_i + sum_j((T_j - T_i) / R_th_ij)

    For a single node with connection to ambient:
        C_th * dT/dt = P - (T - T_ambient) / R_th
        Steady state: T = T_ambient + P * R_th
        Time constant: tau = R_th * C_th
    """

    def __init__(self, T_ambient: float = 25.0):
        self.T_ambient = T_ambient
        self.nodes: List[ThermalNode] = []
        self._node_map: Dict[str, int] = {}

    def add_node(self, node: ThermalNode) -> int:
        """Add a thermal node to the network. Returns the node index."""
        idx = len(self.nodes)
        self.nodes.append(node)
        self._node_map[node.name] = idx
        return idx

    def get_node(self, name: str) -> ThermalNode:
        """Get a node by name."""
        return self.nodes[self._node_map[name]]

    @property
    def num_nodes(self) -> int:
        return len(self.nodes)

    def build_conductance_matrix(self) -> np.ndarray:
        """Build the thermal conductance matrix G such that G @ T = P_effective.

        G[i,i] = sum of 1/R_th for all connections of node i (including ambient)
        G[i,j] = -1/R_th_ij for connected nodes i and j
        """
        n = self.num_nodes
        G = np.zeros((n, n))

        for i, node in enumerate(self.nodes):
            for neighbor, r_th in node.connections:
                if r_th > 0:
                    j = self._node_map[neighbor.name]
                    conductance = 1.0 / r_th
                    G[i, i] += conductance
                    G[i, j] -= conductance

        return G

    def build_capacitance_vector(self) -> np.ndarray:
        """Build the thermal capacitance vector."""
        return np.array([node.C_th for node in self.nodes])

    def get_temperatures(self) -> np.ndarray:
        """Return current temperatures of all nodes."""
        return np.array([node.temperature for node in self.nodes])

    def set_temperatures(self, T: np.ndarray):
        """Set temperatures for all nodes."""
        for i, node in enumerate(self.nodes):
            node.temperature = T[i]

    def steady_state(self, power: np.ndarray) -> np.ndarray:
        """Compute steady-state temperatures given power dissipation at each node.

        For a simple chain: junction -> case -> heatsink -> ambient,
        T_j = T_ambient + P * (R_jc + R_ch + R_ha)
        """
        n = self.num_nodes
        G = self.build_conductance_matrix()

        # Add ambient contribution for nodes that have R_th to ambient
        # The last node in the chain connects to ambient through its own R_th
        P_eff = power.copy()

        # For nodes connected to ambient (identified by having self.R_th > 0
        # but not necessarily connected to another node), we need the ambient term
        # Actually, we handle ambient connections explicitly:
        # If a node has fewer connections than expected, its R_th connects to ambient
        for i, node in enumerate(self.nodes):
            # Check if this node has an ambient connection
            # Convention: node.R_th is the resistance to the next stage.
            # The last node's R_th connects to ambient.
            connected_names = {n.name for n, _ in node.connections}
            all_other_names = {self.nodes[j].name for j in range(n) if j != i}
            # If this node is not connected to all others, it may connect to ambient
            # Simple approach: if node has ambient_connected flag or is the last node
            pass

        # For general networks, solve G @ (T - T_ambient) = P
        # where G includes all thermal conductances
        # If G is singular (isolated nodes), add ambient connection for boundary nodes

        # Identify boundary nodes (those with ambient connection)
        # A node connects to ambient if it has R_th > 0 and the number of
        # internal connections is less than what would make it fully internal
        ambient_conductances = np.zeros(n)
        for i, node in enumerate(self.nodes):
            internal_conductance = sum(1.0 / r for _, r in node.connections if r > 0)
            if G[i, i] < 1e-15 and node.R_th > 0:
                # Isolated node - connects to ambient through R_th
                ambient_conductances[i] = 1.0 / node.R_th
            elif node.R_th > 0:
                # Check if this node should also connect to ambient
                # (e.g., last node in chain)
                pass

        # Build system: for each node i:
        # C_i * dT_i/dt = P_i - sum_j((T_i - T_j)/R_ij) - (T_i - T_amb)/R_amb_i
        # Steady state: P_i = sum_j((T_i - T_j)/R_ij) + (T_i - T_amb)/R_amb_i
        # Rewrite as: (G + diag(G_amb)) @ T = P + G_amb * T_amb

        G_total = G.copy()
        G_total += np.diag(ambient_conductances)

        rhs = P_eff + ambient_conductances * self.T_ambient

        # If matrix is still singular, use a default approach
        if np.abs(np.linalg.det(G_total)) < 1e-30:
            # Fallback: simple chain calculation
            return self._chain_steady_state(power)

        T = np.linalg.solve(G_total, rhs)
        self.set_temperatures(T)
        return T

    def _chain_steady_state(self, power: np.ndarray) -> np.ndarray:
        """Compute steady state for a simple chain topology.

        For a chain junction -> case -> heatsink -> ambient:
        Each node's temperature rise = P * sum of downstream R_th values.
        """
        n = self.num_nodes
        T = np.full(n, self.T_ambient)

        # Total thermal resistance from each node to ambient
        # is the sum of R_th values from that node outward
        total_R = np.zeros(n)
        cumulative_R = 0.0
        for i in range(n - 1, -1, -1):
            cumulative_R += self.nodes[i].R_th
            total_R[i] = cumulative_R

        # Total power flowing through each node
        # In a chain, power from upstream nodes flows through downstream nodes
        for i in range(n):
            T[i] = self.T_ambient + power[i] * total_R[i]

        self.set_temperatures(T)
        return T

    def compute_derivatives(self, T: np.ndarray, power: np.ndarray) -> np.ndarray:
        """Compute dT/dt for all nodes.

        dT_i/dt = (P_i - sum_j((T_i - T_j)/R_ij) - (T_i - T_amb)/R_amb_i) / C_th_i
        """
        n = self.num_nodes
        dTdt = np.zeros(n)

        for i, node in enumerate(self.nodes):
            heat_loss = 0.0

            # Heat flow to connected nodes
            for neighbor, r_th in node.connections:
                j = self._node_map[neighbor.name]
                if r_th > 0:
                    heat_loss += (T[i] - T[j]) / r_th

            # Heat flow to ambient (for boundary nodes)
            # A node connects to ambient if it's the last in its chain
            # We determine this by checking if it has ambient_R_th set
            if node.R_th > 0 and self._is_boundary_node(i):
                heat_loss += (T[i] - self.T_ambient) / node.R_th

            dTdt[i] = (power[i] - heat_loss) / node.C_th

        return dTdt

    def _is_boundary_node(self, idx: int) -> bool:
        """Check if a node is a boundary node (connects to ambient).

        A node is a boundary node if it has no connections to other internal nodes
        through its own R_th, or if it's explicitly the last node in a chain.
        """
        node = self.nodes[idx]
        # For single-node networks, the node always connects to ambient
        if self.num_nodes == 1:
            return True
        # For multi-node networks, check if this node has any downstream connections
        # Convention: the last node in the chain connects to ambient
        # A node is boundary if it only has connections to nodes with lower indices
        # (i.e., it doesn't connect forward in the chain)
        connected_indices = {self._node_map[n.name] for n, _ in node.connections}
        # If all connected nodes have smaller indices, this is a boundary node
        return all(j < idx for j in connected_indices) or len(connected_indices) == 0


def create_single_node_network(R_th: float, C_th: float,
                                T_ambient: float = 25.0,
                                T_initial: float = 25.0) -> ThermalNetwork:
    """Create a simple single-node thermal network.

    Models: P -> R_th -> T_ambient
    Equation: C_th * dT/dt = P - (T - T_ambient) / R_th
    Steady state: T = T_ambient + P * R_th
    Time constant: tau = R_th * C_th
    """
    network = ThermalNetwork(T_ambient=T_ambient)
    node = ThermalNode("junction", R_th=R_th, C_th=C_th,
                       initial_temperature=T_initial)
    network.add_node(node)
    return network


def create_three_stage_network(R_jc: float, C_j: float,
                                R_ch: float, C_c: float,
                                R_ha: float, C_h: float,
                                T_ambient: float = 25.0) -> ThermalNetwork:
    """Create a three-stage thermal network: junction -> case -> heatsink -> ambient.

    Parameters:
        R_jc: Junction-to-case thermal resistance (C/W)
        C_j: Junction thermal capacitance (J/C)
        R_ch: Case-to-heatsink thermal resistance (C/W)
        C_c: Case thermal capacitance (J/C)
        R_ha: Heatsink-to-ambient thermal resistance (C/W)
        C_h: Heatsink thermal capacitance (J/C)
        T_ambient: Ambient temperature (C)
    """
    network = ThermalNetwork(T_ambient=T_ambient)

    junction = ThermalNode("junction", R_th=R_jc, C_th=C_j,
                           initial_temperature=T_ambient)
    case = ThermalNode("case", R_th=R_ch, C_th=C_c,
                       initial_temperature=T_ambient)
    heatsink = ThermalNode("heatsink", R_th=R_ha, C_th=C_h,
                           initial_temperature=T_ambient)

    network.add_node(junction)
    network.add_node(case)
    network.add_node(heatsink)

    junction.connect(case, R_jc)
    case.connect(heatsink, R_ch)

    return network
