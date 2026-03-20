"""Models endpoint.

GET /api/v1/models - List available device models.
GET /api/v1/models/{name} - Get model details.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel as PydanticModel
from typing import Any

router = APIRouter()

# Registry of available device models with their metadata
_MODEL_REGISTRY: dict[str, dict[str, Any]] = {
    "resistor": {
        "name": "resistor",
        "description": "Linear resistor with temperature coefficients",
        "prefix": "R",
        "parameters": {
            "R": {"description": "Resistance in Ohms", "unit": "Ohm", "default": 1000.0},
            "TC1": {"description": "First-order temperature coefficient", "unit": "1/C", "default": 0.0},
            "TC2": {"description": "Second-order temperature coefficient", "unit": "1/C^2", "default": 0.0},
            "TNOM": {"description": "Nominal temperature", "unit": "C", "default": 27.0},
        },
        "nodes": 2,
        "category": "passive",
    },
    "capacitor": {
        "name": "capacitor",
        "description": "Linear capacitor with initial condition support",
        "prefix": "C",
        "parameters": {
            "C": {"description": "Capacitance in Farads", "unit": "F", "default": 1e-6},
            "IC": {"description": "Initial voltage across capacitor", "unit": "V", "default": 0.0},
        },
        "nodes": 2,
        "category": "passive",
    },
    "inductor": {
        "name": "inductor",
        "description": "Linear inductor with initial condition support",
        "prefix": "L",
        "parameters": {
            "L": {"description": "Inductance in Henries", "unit": "H", "default": 1e-3},
            "IC": {"description": "Initial current through inductor", "unit": "A", "default": 0.0},
        },
        "nodes": 2,
        "category": "passive",
    },
    "diode": {
        "name": "diode",
        "description": "PN junction diode (Shockley model)",
        "prefix": "D",
        "parameters": {
            "IS": {"description": "Saturation current", "unit": "A", "default": 1e-14},
            "N": {"description": "Emission coefficient", "unit": "", "default": 1.0},
            "BV": {"description": "Reverse breakdown voltage", "unit": "V", "default": 100.0},
            "RS": {"description": "Series resistance", "unit": "Ohm", "default": 0.0},
            "CJO": {"description": "Zero-bias junction capacitance", "unit": "F", "default": 0.0},
        },
        "nodes": 2,
        "category": "semiconductor",
    },
    "bjt": {
        "name": "bjt",
        "description": "Bipolar Junction Transistor (Ebers-Moll / Gummel-Poon)",
        "prefix": "Q",
        "parameters": {
            "IS": {"description": "Saturation current", "unit": "A", "default": 1e-16},
            "BF": {"description": "Forward current gain", "unit": "", "default": 100.0},
            "BR": {"description": "Reverse current gain", "unit": "", "default": 1.0},
            "NF": {"description": "Forward emission coefficient", "unit": "", "default": 1.0},
            "NR": {"description": "Reverse emission coefficient", "unit": "", "default": 1.0},
        },
        "nodes": 3,
        "category": "semiconductor",
    },
    "mosfet": {
        "name": "mosfet",
        "description": "MOSFET (Level 1-3, BSIM3/4)",
        "prefix": "M",
        "parameters": {
            "VTO": {"description": "Threshold voltage", "unit": "V", "default": 0.7},
            "KP": {"description": "Transconductance parameter", "unit": "A/V^2", "default": 2e-5},
            "W": {"description": "Channel width", "unit": "m", "default": 10e-6},
            "L": {"description": "Channel length", "unit": "m", "default": 1e-6},
            "LAMBDA": {"description": "Channel-length modulation", "unit": "1/V", "default": 0.0},
        },
        "nodes": 4,
        "category": "semiconductor",
    },
    "voltage_source": {
        "name": "voltage_source",
        "description": "Independent voltage source (DC, SINE, PULSE, EXP, SFFM, PWL, NOISE, CHIRP, ARB)",
        "prefix": "V",
        "parameters": {
            "DC": {"description": "DC voltage value", "unit": "V", "default": 0.0},
        },
        "nodes": 2,
        "category": "source",
    },
    "current_source": {
        "name": "current_source",
        "description": "Independent current source (DC, SINE, PULSE, EXP, SFFM, PWL, NOISE, CHIRP, ARB)",
        "prefix": "I",
        "parameters": {
            "DC": {"description": "DC current value", "unit": "A", "default": 0.0},
        },
        "nodes": 2,
        "category": "source",
    },
    "behavioral_source": {
        "name": "behavioral_source",
        "description": "Arbitrary behavioral voltage/current source defined by expression",
        "prefix": "B",
        "parameters": {
            "expression": {"description": "Mathematical expression", "unit": "", "default": "0"},
        },
        "nodes": 2,
        "category": "source",
    },
    "subcircuit": {
        "name": "subcircuit",
        "description": "Subcircuit instance (hierarchical design block)",
        "prefix": "X",
        "parameters": {},
        "nodes": -1,  # variable
        "category": "hierarchical",
    },
}


class ModelSummary(PydanticModel):
    """Short model summary for listing."""
    name: str
    prefix: str
    description: str
    category: str
    nodes: int


class ModelDetail(PydanticModel):
    """Full model detail."""
    name: str
    prefix: str
    description: str
    category: str
    nodes: int
    parameters: dict[str, Any]


class ModelsListResponse(PydanticModel):
    """Response for model listing."""
    models: list[ModelSummary]
    count: int


@router.get("/models", response_model=ModelsListResponse)
def list_models():
    """List all available device models."""
    summaries = []
    for key, info in _MODEL_REGISTRY.items():
        summaries.append(ModelSummary(
            name=info["name"],
            prefix=info["prefix"],
            description=info["description"],
            category=info["category"],
            nodes=info["nodes"],
        ))
    return ModelsListResponse(models=summaries, count=len(summaries))


@router.get("/models/{name}", response_model=ModelDetail)
def get_model(name: str):
    """Get details for a specific model."""
    info = _MODEL_REGISTRY.get(name.lower())
    if info is None:
        raise HTTPException(status_code=404, detail=f"Model '{name}' not found")
    return ModelDetail(
        name=info["name"],
        prefix=info["prefix"],
        description=info["description"],
        category=info["category"],
        nodes=info["nodes"],
        parameters=info["parameters"],
    )
