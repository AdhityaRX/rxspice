"""Tests for CircuitForge Pro REST API and SDK.

Covers:
- Health endpoint
- Version endpoint
- Simulate endpoint with RC circuit
- Models listing
- Model detail
- Project CRUD (create, list, get, update, delete)
- Export JSON
- Export CSV
- SDK Circuit class
- SDK Trace class (mean, rms, pk_pk)
- SDK Simulation class
"""

import sys
import os
import json
import math

# Add project root to path so imports work
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, PROJECT_ROOT)

import pytest
import numpy as np
from fastapi.testclient import TestClient

from api.server import app
from api.sdk.circuitforge import Circuit, Simulation, Trace, from_string, _parse_eng_value


client = TestClient(app)

# ----- Simple RC circuit netlist for testing -----
RC_NETLIST = """\
* Simple RC Circuit
V1 1 0 5
R1 1 2 1000
C1 2 0 1e-6
.end
"""

# Resistor divider for predictable DC results
DIVIDER_NETLIST = """\
* Voltage Divider
V1 1 0 10
R1 1 2 1000
R2 2 0 1000
.end
"""


# =============================================================================
# API Health & Version Tests
# =============================================================================

class TestHealthAndVersion:
    def test_health_check(self):
        """GET /api/v1/health returns healthy status."""
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "service" in data

    def test_version(self):
        """GET /api/v1/version returns version info."""
        response = client.get("/api/v1/version")
        assert response.status_code == 200
        data = response.json()
        assert "version" in data
        assert "api_version" in data
        assert data["api_version"] == "v1"


# =============================================================================
# Simulate Endpoint Tests
# =============================================================================

class TestSimulate:
    def test_simulate_rc_circuit(self):
        """POST /api/v1/simulate with RC circuit returns valid results."""
        response = client.post("/api/v1/simulate", json={
            "netlist": RC_NETLIST,
            "analysis": "op",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["analysis"] == "op"
        assert len(data["node_voltages"]) > 0

    def test_simulate_voltage_divider(self):
        """Voltage divider should give V(2) = 5.0V."""
        response = client.post("/api/v1/simulate", json={
            "netlist": DIVIDER_NETLIST,
            "analysis": "op",
        })
        assert response.status_code == 200
        data = response.json()
        # Find node 2 voltage
        node2_v = None
        for nv in data["node_voltages"]:
            if nv["node"] == "2":
                node2_v = nv["voltage"]
                break
        assert node2_v is not None
        assert abs(node2_v - 5.0) < 0.01

    def test_simulate_empty_netlist(self):
        """Empty netlist should return 400 error."""
        response = client.post("/api/v1/simulate", json={
            "netlist": "",
            "analysis": "op",
        })
        assert response.status_code == 400

    def test_simulate_returns_branch_currents(self):
        """Simulation results should include branch currents for voltage sources."""
        response = client.post("/api/v1/simulate", json={
            "netlist": DIVIDER_NETLIST,
            "analysis": "op",
        })
        data = response.json()
        assert len(data["branch_currents"]) > 0


# =============================================================================
# Models Endpoint Tests
# =============================================================================

class TestModels:
    def test_list_models(self):
        """GET /api/v1/models returns a list of available models."""
        response = client.get("/api/v1/models")
        assert response.status_code == 200
        data = response.json()
        assert "models" in data
        assert "count" in data
        assert data["count"] > 0
        # Check known models exist
        model_names = [m["name"] for m in data["models"]]
        assert "resistor" in model_names
        assert "capacitor" in model_names

    def test_get_model_detail(self):
        """GET /api/v1/models/resistor returns model details."""
        response = client.get("/api/v1/models/resistor")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "resistor"
        assert data["prefix"] == "R"
        assert "parameters" in data
        assert "R" in data["parameters"]

    def test_get_model_not_found(self):
        """GET /api/v1/models/nonexistent returns 404."""
        response = client.get("/api/v1/models/nonexistent")
        assert response.status_code == 404


# =============================================================================
# Projects CRUD Tests
# =============================================================================

class TestProjects:
    def test_create_project(self):
        """POST /api/v1/projects creates a project and returns it."""
        response = client.post("/api/v1/projects", json={
            "name": "Test Project",
            "description": "A test circuit project",
            "netlist": DIVIDER_NETLIST,
        })
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Project"
        assert "id" in data
        assert "created_at" in data
        return data["id"]

    def test_list_projects(self):
        """GET /api/v1/projects returns project list."""
        # Create one first
        client.post("/api/v1/projects", json={"name": "List Test"})
        response = client.get("/api/v1/projects")
        assert response.status_code == 200
        data = response.json()
        assert "projects" in data
        assert data["count"] >= 1

    def test_get_project(self):
        """GET /api/v1/projects/{id} retrieves a specific project."""
        create_resp = client.post("/api/v1/projects", json={
            "name": "Get Test",
            "netlist": RC_NETLIST,
        })
        project_id = create_resp.json()["id"]
        response = client.get(f"/api/v1/projects/{project_id}")
        assert response.status_code == 200
        assert response.json()["name"] == "Get Test"

    def test_update_project(self):
        """PUT /api/v1/projects/{id} updates a project."""
        create_resp = client.post("/api/v1/projects", json={"name": "Update Test"})
        project_id = create_resp.json()["id"]
        response = client.put(f"/api/v1/projects/{project_id}", json={
            "name": "Updated Name",
            "description": "Updated description",
        })
        assert response.status_code == 200
        assert response.json()["name"] == "Updated Name"
        assert response.json()["description"] == "Updated description"

    def test_delete_project(self):
        """DELETE /api/v1/projects/{id} removes a project."""
        create_resp = client.post("/api/v1/projects", json={"name": "Delete Test"})
        project_id = create_resp.json()["id"]
        response = client.delete(f"/api/v1/projects/{project_id}")
        assert response.status_code == 204
        # Verify it's gone
        get_resp = client.get(f"/api/v1/projects/{project_id}")
        assert get_resp.status_code == 404

    def test_get_project_not_found(self):
        """GET /api/v1/projects/{bad_id} returns 404."""
        response = client.get("/api/v1/projects/nonexistent-id")
        assert response.status_code == 404


# =============================================================================
# Export Tests
# =============================================================================

class TestExport:
    def test_export_json(self):
        """GET /api/v1/export/json returns JSON simulation results."""
        response = client.get("/api/v1/export/json", params={
            "netlist": DIVIDER_NETLIST,
            "analysis": "op",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["format"] == "json"
        assert "results" in data
        assert "node_voltages" in data["results"]

    def test_export_csv(self):
        """GET /api/v1/export/csv returns CSV data."""
        response = client.get("/api/v1/export/csv", params={
            "netlist": DIVIDER_NETLIST,
            "analysis": "op",
        })
        assert response.status_code == 200
        assert "text/csv" in response.headers["content-type"]
        content = response.text
        assert "type,name,value" in content
        assert "node_voltage" in content

    def test_export_invalid_format(self):
        """GET /api/v1/export/xml returns 400 for unsupported format."""
        response = client.get("/api/v1/export/xml", params={
            "netlist": DIVIDER_NETLIST,
        })
        assert response.status_code == 400


# =============================================================================
# SDK Tests
# =============================================================================

class TestSDKTrace:
    def test_trace_mean(self):
        """Trace.mean() computes arithmetic mean correctly."""
        t = np.array([0.0, 1.0, 2.0, 3.0])
        d = np.array([2.0, 4.0, 6.0, 8.0])
        trace = Trace("V(test)", t, d)
        assert trace.mean() == 5.0

    def test_trace_rms(self):
        """Trace.rms() computes root-mean-square correctly."""
        t = np.array([0.0, 1.0, 2.0, 3.0])
        d = np.array([1.0, -1.0, 1.0, -1.0])
        trace = Trace("V(test)", t, d)
        assert abs(trace.rms() - 1.0) < 1e-10

    def test_trace_rms_sine(self):
        """Trace.rms() of a sine wave should be amplitude / sqrt(2)."""
        amplitude = 5.0
        t = np.linspace(0, 2 * np.pi, 10000)
        d = amplitude * np.sin(t)
        trace = Trace("V(sine)", t, d)
        expected_rms = amplitude / math.sqrt(2)
        assert abs(trace.rms() - expected_rms) < 0.01

    def test_trace_pk_pk(self):
        """Trace.pk_pk() computes peak-to-peak correctly."""
        t = np.array([0.0, 1.0, 2.0, 3.0])
        d = np.array([-3.0, 1.0, 5.0, 2.0])
        trace = Trace("V(test)", t, d)
        assert trace.pk_pk() == 8.0

    def test_trace_empty(self):
        """Trace methods handle empty data gracefully."""
        trace = Trace("V(empty)", np.array([]), np.array([]))
        assert trace.mean() == 0.0
        assert trace.rms() == 0.0
        assert trace.pk_pk() == 0.0

    def test_trace_len(self):
        """len(Trace) returns number of data points."""
        t = np.array([0.0, 1.0, 2.0])
        d = np.array([1.0, 2.0, 3.0])
        trace = Trace("V(test)", t, d)
        assert len(trace) == 3


class TestSDKCircuit:
    def test_circuit_from_string(self):
        """from_string() creates a Circuit that can be parsed."""
        circuit = from_string(DIVIDER_NETLIST)
        assert len(circuit.components) > 0
        assert len(circuit.nodes) > 0

    def test_circuit_run_op(self):
        """Circuit.run_op() returns a valid Simulation."""
        circuit = from_string(DIVIDER_NETLIST)
        sim = circuit.run_op()
        assert isinstance(sim, Simulation)
        assert sim.analysis == "op"
        assert len(sim.trace_names) > 0

    def test_circuit_op_voltage_divider(self):
        """Voltage divider: V(node2) should be half the supply."""
        circuit = from_string(DIVIDER_NETLIST)
        sim = circuit.run_op()
        # Find the trace for node 2
        v2_trace = None
        for name in sim.trace_names:
            if "2" in name and name.startswith("V"):
                v2_trace = sim.get_trace(name)
                break
        assert v2_trace is not None
        assert abs(v2_trace.data[0] - 5.0) < 0.01


class TestSDKSimulation:
    def test_simulation_get_trace(self):
        """Simulation.get_trace() returns correct trace."""
        t = np.array([0.0])
        traces = {
            "V(1)": Trace("V(1)", t, np.array([5.0])),
            "V(2)": Trace("V(2)", t, np.array([2.5])),
        }
        sim = Simulation("op", traces, t)
        trace = sim.get_trace("V(1)")
        assert trace.data[0] == 5.0

    def test_simulation_get_trace_case_insensitive(self):
        """get_trace() is case-insensitive."""
        t = np.array([0.0])
        traces = {"V(out)": Trace("V(out)", t, np.array([3.3]))}
        sim = Simulation("op", traces, t)
        assert sim.get_trace("v(out)").data[0] == 3.3

    def test_simulation_get_trace_not_found(self):
        """get_trace() raises KeyError for missing trace."""
        sim = Simulation("op", {}, np.array([0.0]))
        with pytest.raises(KeyError):
            sim.get_trace("V(nonexistent)")


class TestParseEngValue:
    def test_millis(self):
        assert _parse_eng_value("10m") == 0.01

    def test_kilo(self):
        assert _parse_eng_value("4.7k") == 4700.0

    def test_micro(self):
        assert _parse_eng_value("100u") == pytest.approx(100e-6)

    def test_plain_float(self):
        assert _parse_eng_value("1000") == 1000.0

    def test_nano(self):
        assert _parse_eng_value("47n") == pytest.approx(47e-9)
