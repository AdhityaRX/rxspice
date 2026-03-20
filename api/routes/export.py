"""Export endpoint.

GET /api/v1/export/{format} - Export simulation results in CSV or JSON.
"""

from __future__ import annotations

import csv
import io
from typing import Any, Optional
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel

from core.netlist.parser import NetlistParser, ParseError
from core.engine.mna_solver import MNASolver, MNAComponent
from api.routes.simulate import _build_mna_components

router = APIRouter()


class ExportRequest(BaseModel):
    """Query parameters for export."""
    netlist: str
    analysis: str = "op"


def _run_simulation(netlist: str) -> dict[str, Any]:
    """Run a simulation and return raw results dict."""
    parser = NetlistParser()
    try:
        circuit = parser.parse(netlist)
    except (ParseError, Exception) as exc:
        raise HTTPException(status_code=400, detail=f"Netlist parse error: {exc}")

    if not circuit.components:
        raise HTTPException(status_code=400, detail="No components found in netlist")

    mna_components = _build_mna_components(circuit)
    if not mna_components:
        raise HTTPException(status_code=400, detail="No simulatable components found")

    solver = MNASolver()
    for comp in mna_components:
        solver.add_component(comp)

    try:
        solver.build(omega=0.0)
        result = solver.solve()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Simulation error: {exc}")

    return {
        "node_voltages": {str(k): v for k, v in result.node_voltages.items()},
        "branch_currents": result.branch_currents,
    }


@router.get("/export/{fmt}")
def export_results(
    fmt: str,
    netlist: str = Query(..., description="SPICE netlist string"),
    analysis: str = Query("op", description="Analysis type"),
):
    """Export simulation results in the requested format.

    Supported formats: csv, json.
    """
    fmt_lower = fmt.lower()
    if fmt_lower not in ("csv", "json"):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported export format '{fmt}'. Use 'csv' or 'json'.",
        )

    results = _run_simulation(netlist)

    if fmt_lower == "json":
        return JSONResponse(content={
            "format": "json",
            "analysis": analysis,
            "results": results,
        })

    elif fmt_lower == "csv":
        output = io.StringIO()
        writer = csv.writer(output)

        # Node voltages section
        writer.writerow(["type", "name", "value"])
        for node, voltage in sorted(results["node_voltages"].items()):
            writer.writerow(["node_voltage", f"V({node})", f"{voltage:.12g}"])

        # Branch currents section
        for source, current in sorted(results["branch_currents"].items()):
            writer.writerow(["branch_current", f"I({source})", f"{current:.12g}"])

        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=simulation_results.csv"},
        )
