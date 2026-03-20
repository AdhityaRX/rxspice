"""Electro-Thermal Co-Simulation Engine for CircuitForge Pro.

Provides thermal RC network modeling, transient thermal simulation,
and bidirectional SPICE-thermal coupling.

Modules:
    thermal_network: Cauer/Foster thermal RC network models.
    thermal_solver: Transient thermal solver using trapezoidal integration.
    coupling: Bidirectional electro-thermal coupling coordinator.
"""

from thermal.thermal_network import (
    ThermalNode,
    ThermalNetwork,
    create_single_node_network,
    create_three_stage_network,
)

from thermal.thermal_solver import (
    ThermalSolver,
    ThermalResult,
)

from thermal.coupling import (
    ThermalCoupler,
    DeviceModel,
    SpiceSolverInterface,
    CouplingResult,
)

__all__ = [
    "ThermalNode",
    "ThermalNetwork",
    "ThermalSolver",
    "ThermalResult",
    "ThermalCoupler",
    "DeviceModel",
    "SpiceSolverInterface",
    "CouplingResult",
    "create_single_node_network",
    "create_three_stage_network",
]
