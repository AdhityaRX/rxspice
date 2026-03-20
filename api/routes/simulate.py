"""Simulation endpoint.

POST /api/v1/simulate - Parse netlist, run simulation, return results.
"""

from __future__ import annotations

from typing import Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core.netlist.parser import NetlistParser, ParseError
from core.engine.mna_solver import MNASolver, MNAComponent, MNAResult

router = APIRouter()


class SimulateRequest(BaseModel):
    """Request body for simulation."""
    netlist: str
    analysis: str = "op"  # op, ac, dc, tran
    options: dict[str, Any] = {}


class NodeVoltage(BaseModel):
    """A single node voltage result."""
    node: str
    voltage: float


class BranchCurrent(BaseModel):
    """A single branch current result."""
    source: str
    current: float


class SimulateResponse(BaseModel):
    """Response from simulation."""
    status: str
    analysis: str
    node_voltages: list[NodeVoltage]
    branch_currents: list[BranchCurrent]
    warnings: list[str] = []



def _build_node_map(circuit) -> dict[str, int]:
    """Build a consistent node name -> integer mapping from a parsed circuit.

    Returns:
        Dictionary mapping node name strings to integer IDs for MNA.
    """
    node_map: dict[str, int] = {}
    next_id = 1
    for comp in circuit.components:
        for n in comp.nodes:
            lower = n.lower()
            if lower in ("0", "gnd", "ground"):
                node_map[n] = 0
            elif n not in node_map:
                try:
                    node_map[n] = int(n)
                except ValueError:
                    node_map[n] = next_id
                    next_id += 1
    return node_map


def _build_mna_components(circuit) -> list[MNAComponent]:
    """Convert parsed circuit components to MNA components."""
    mna_components = []
    node_map = _build_node_map(circuit)

    for comp in circuit.components:
        prefix = comp.prefix.lower()
        nodes = [node_map.get(n, 0) for n in comp.nodes]

        if prefix == "r" and comp.value is not None:
            mna_components.append(MNAComponent(
                name=comp.name, comp_type="R",
                nodes=nodes, value=comp.value,
            ))
        elif prefix == "c" and comp.value is not None:
            mna_components.append(MNAComponent(
                name=comp.name, comp_type="C",
                nodes=nodes, value=comp.value,
            ))
        elif prefix == "l" and comp.value is not None:
            mna_components.append(MNAComponent(
                name=comp.name, comp_type="L",
                nodes=nodes, value=comp.value,
            ))
        elif prefix == "v":
            dc_val = comp.value
            if dc_val is None and hasattr(comp, 'source_params') and comp.source_params:
                dc_val = comp.source_params[0]
            dc_val = dc_val if dc_val is not None else 0.0
            mna_components.append(MNAComponent(
                name=comp.name, comp_type="V",
                nodes=nodes, value=dc_val,
            ))
        elif prefix == "i":
            dc_val = comp.value
            if dc_val is None and hasattr(comp, 'source_params') and comp.source_params:
                dc_val = comp.source_params[0]
            dc_val = dc_val if dc_val is not None else 0.0
            mna_components.append(MNAComponent(
                name=comp.name, comp_type="I",
                nodes=nodes, value=dc_val,
            ))

    return mna_components


@router.post("/simulate", response_model=SimulateResponse)
def simulate(request: SimulateRequest):
    """Run a circuit simulation.

    Parses the netlist, builds MNA system, solves, and returns node
    voltages and branch currents.
    """
    # Parse netlist
    parser = NetlistParser()
    try:
        circuit = parser.parse(request.netlist)
    except (ParseError, Exception) as exc:
        raise HTTPException(status_code=400, detail=f"Netlist parse error: {exc}")

    if not circuit.components:
        raise HTTPException(status_code=400, detail="No components found in netlist")

    # Build MNA components
    mna_components = _build_mna_components(circuit)
    if not mna_components:
        raise HTTPException(
            status_code=400,
            detail="No simulatable components found (only R, C, L, V, I supported)",
        )

    # Run operating point analysis (DC)
    solver = MNASolver()
    for comp in mna_components:
        solver.add_component(comp)

    try:
        solver.build(omega=0.0)
        result = solver.solve()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Simulation error: {exc}")

    # Build node name reverse map using the same mapping as _build_mna_components
    name_to_int = _build_node_map(circuit)
    node_int_to_name: dict[int, str] = {}
    for name, int_id in name_to_int.items():
        node_int_to_name[int_id] = name

    # Format results
    node_voltages = []
    for node_id, voltage in sorted(result.node_voltages.items()):
        name = node_int_to_name.get(node_id, str(node_id))
        node_voltages.append(NodeVoltage(node=name, voltage=round(voltage, 12)))

    branch_currents = []
    for source_name, current in sorted(result.branch_currents.items()):
        branch_currents.append(BranchCurrent(source=source_name, current=round(current, 12)))

    return SimulateResponse(
        status="success",
        analysis=request.analysis,
        node_voltages=node_voltages,
        branch_currents=branch_currents,
        warnings=circuit.warnings,
    )
