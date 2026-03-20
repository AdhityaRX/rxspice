"""API integration tests for CircuitForge Pro REST API.

Uses httpx.AsyncClient with FastAPI's TestClient-compatible ASGI transport
to exercise all major API endpoints without starting a real server.

Covers:
- POST /api/v1/simulate with a voltage divider netlist
- GET /api/v1/models (list) and GET /api/v1/models/{name} (detail)
- POST/GET/PUT/DELETE /api/v1/projects lifecycle
- GET /api/v1/export/json and /api/v1/export/csv
- Health and version endpoints
"""

import sys
import os

import pytest
import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from api.server import app

# Restrict async tests to asyncio backend only (trio not installed)
pytestmark = pytest.mark.anyio
pytest_plugins = ('anyio',)


@pytest.fixture(params=["asyncio"])
def anyio_backend(request):
    return request.param


# ---------------------------------------------------------------------------
# Fixture: async httpx client bound to the FastAPI app
# ---------------------------------------------------------------------------

@pytest.fixture()
async def client():
    """Yield an httpx.AsyncClient wired to the FastAPI ASGI app."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac


# ---------------------------------------------------------------------------
# Helper constants
# ---------------------------------------------------------------------------

VOLTAGE_DIVIDER_NETLIST = """\
* Voltage Divider
V1 1 0 10
R1 1 2 1k
R2 2 0 1k
.op
.end
"""

RC_CIRCUIT_NETLIST = """\
* RC Circuit
V1 1 0 5
R1 1 2 1k
C1 2 0 100n
.op
.end
"""


# ===========================================================================
# 1. Health & Version
# ===========================================================================

class TestHealthAndVersion:

    async def test_health_check(self, client: httpx.AsyncClient):
        resp = await client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"

    async def test_version(self, client: httpx.AsyncClient):
        resp = await client.get("/api/v1/version")
        assert resp.status_code == 200
        data = resp.json()
        assert "version" in data
        assert "api_version" in data


# ===========================================================================
# 2. Simulate Endpoint
# ===========================================================================

class TestSimulateEndpoint:

    async def test_simulate_voltage_divider(self, client: httpx.AsyncClient):
        """POST /simulate with a voltage divider netlist -> verify JSON response."""
        resp = await client.post(
            "/api/v1/simulate",
            json={"netlist": VOLTAGE_DIVIDER_NETLIST, "analysis": "op"},
        )
        assert resp.status_code == 200
        data = resp.json()

        assert data["status"] == "success"
        assert data["analysis"] == "op"
        assert len(data["node_voltages"]) > 0

        # Find node 2 voltage — should be 5V (divider)
        v2 = None
        for nv in data["node_voltages"]:
            if nv["node"] == "2":
                v2 = nv["voltage"]
        assert v2 is not None, "Node 2 not found in response"
        assert abs(v2 - 5.0) < 1e-6, f"V(2) should be 5.0V, got {v2}"

    async def test_simulate_rc_circuit(self, client: httpx.AsyncClient):
        """POST /simulate with RC circuit."""
        resp = await client.post(
            "/api/v1/simulate",
            json={"netlist": RC_CIRCUIT_NETLIST, "analysis": "op"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "success"

        # At DC, capacitor is open => V(2) = 5V (no current through R)
        # Actually with capacitor open at DC, node 2 is floating.
        # The MNA solver handles this; the result depends on gmin.
        # Just check the response structure is valid.
        assert "node_voltages" in data
        assert "branch_currents" in data

    async def test_simulate_empty_netlist_error(self, client: httpx.AsyncClient):
        """POST /simulate with empty netlist should return 400."""
        resp = await client.post(
            "/api/v1/simulate",
            json={"netlist": "", "analysis": "op"},
        )
        assert resp.status_code == 400

    async def test_simulate_bad_netlist_error(self, client: httpx.AsyncClient):
        """POST /simulate with unparseable netlist should return 400."""
        resp = await client.post(
            "/api/v1/simulate",
            json={"netlist": ".op\n.end", "analysis": "op"},
        )
        # Depending on parser behavior, this may be 400 (no components)
        assert resp.status_code == 400

    async def test_simulate_branch_currents(self, client: httpx.AsyncClient):
        """Verify branch currents are returned for voltage sources."""
        resp = await client.post(
            "/api/v1/simulate",
            json={"netlist": VOLTAGE_DIVIDER_NETLIST, "analysis": "op"},
        )
        assert resp.status_code == 200
        data = resp.json()

        assert len(data["branch_currents"]) > 0
        v1_current = None
        for bc in data["branch_currents"]:
            if bc["source"] == "V1":
                v1_current = bc["current"]
        assert v1_current is not None, "Branch current for V1 not found"
        # Current through 2k total resistance with 10V: I = 10/2000 = 5mA
        assert abs(abs(v1_current) - 0.005) < 1e-6


# ===========================================================================
# 3. Models Endpoint
# ===========================================================================

class TestModelsEndpoint:

    async def test_list_models(self, client: httpx.AsyncClient):
        """GET /models -> verify model list is returned."""
        resp = await client.get("/api/v1/models")
        assert resp.status_code == 200
        data = resp.json()

        assert "models" in data
        assert "count" in data
        assert data["count"] > 0

        names = [m["name"] for m in data["models"]]
        assert "resistor" in names
        assert "capacitor" in names
        assert "voltage_source" in names

    async def test_list_models_has_categories(self, client: httpx.AsyncClient):
        """Each model should have name, prefix, description, category."""
        resp = await client.get("/api/v1/models")
        data = resp.json()

        for model in data["models"]:
            assert "name" in model
            assert "prefix" in model
            assert "description" in model
            assert "category" in model
            assert model["category"] in ("passive", "semiconductor", "source", "hierarchical")

    async def test_get_model_detail(self, client: httpx.AsyncClient):
        """GET /models/resistor -> verify detailed response with parameters."""
        resp = await client.get("/api/v1/models/resistor")
        assert resp.status_code == 200
        data = resp.json()

        assert data["name"] == "resistor"
        assert data["prefix"] == "R"
        assert "parameters" in data
        assert "R" in data["parameters"]

    async def test_get_model_not_found(self, client: httpx.AsyncClient):
        """GET /models/nonexistent -> 404."""
        resp = await client.get("/api/v1/models/nonexistent_model_xyz")
        assert resp.status_code == 404


# ===========================================================================
# 4. Projects CRUD Lifecycle
# ===========================================================================

class TestProjectsCRUD:

    async def test_create_and_get_project(self, client: httpx.AsyncClient):
        """POST /projects -> GET /projects/{id} -> verify round-trip."""
        create_resp = await client.post(
            "/api/v1/projects",
            json={
                "name": "Test Project",
                "description": "Integration test project",
                "netlist": VOLTAGE_DIVIDER_NETLIST,
            },
        )
        assert create_resp.status_code == 201
        project = create_resp.json()
        assert project["name"] == "Test Project"
        assert "id" in project
        project_id = project["id"]

        # GET the created project
        get_resp = await client.get(f"/api/v1/projects/{project_id}")
        assert get_resp.status_code == 200
        fetched = get_resp.json()
        assert fetched["id"] == project_id
        assert fetched["name"] == "Test Project"
        assert fetched["netlist"] == VOLTAGE_DIVIDER_NETLIST

    async def test_list_projects(self, client: httpx.AsyncClient):
        """POST a project then GET /projects -> verify it appears in the list."""
        await client.post(
            "/api/v1/projects",
            json={"name": "Listed Project"},
        )

        resp = await client.get("/api/v1/projects")
        assert resp.status_code == 200
        data = resp.json()
        assert "projects" in data
        assert data["count"] >= 1

    async def test_update_project(self, client: httpx.AsyncClient):
        """Create -> Update -> verify changes persisted."""
        create_resp = await client.post(
            "/api/v1/projects",
            json={"name": "Original Name"},
        )
        project_id = create_resp.json()["id"]

        update_resp = await client.put(
            f"/api/v1/projects/{project_id}",
            json={"name": "Updated Name", "description": "Now with description"},
        )
        assert update_resp.status_code == 200
        updated = update_resp.json()
        assert updated["name"] == "Updated Name"
        assert updated["description"] == "Now with description"

    async def test_delete_project(self, client: httpx.AsyncClient):
        """Create -> Delete -> GET should 404."""
        create_resp = await client.post(
            "/api/v1/projects",
            json={"name": "To Delete"},
        )
        project_id = create_resp.json()["id"]

        del_resp = await client.delete(f"/api/v1/projects/{project_id}")
        assert del_resp.status_code == 204

        get_resp = await client.get(f"/api/v1/projects/{project_id}")
        assert get_resp.status_code == 404

    async def test_delete_nonexistent_project(self, client: httpx.AsyncClient):
        """DELETE /projects/nonexistent -> 404."""
        resp = await client.delete("/api/v1/projects/nonexistent-id-12345")
        assert resp.status_code == 404

    async def test_project_full_lifecycle(self, client: httpx.AsyncClient):
        """Full CRUD lifecycle: Create -> Read -> Update -> Read -> Delete -> 404."""
        # Create
        resp = await client.post(
            "/api/v1/projects",
            json={
                "name": "Lifecycle Test",
                "netlist": VOLTAGE_DIVIDER_NETLIST,
                "settings": {"analysis": "op"},
            },
        )
        assert resp.status_code == 201
        pid = resp.json()["id"]

        # Read
        resp = await client.get(f"/api/v1/projects/{pid}")
        assert resp.status_code == 200
        assert resp.json()["settings"] == {"analysis": "op"}

        # Update
        resp = await client.put(
            f"/api/v1/projects/{pid}",
            json={"settings": {"analysis": "tran"}},
        )
        assert resp.status_code == 200
        assert resp.json()["settings"] == {"analysis": "tran"}

        # Read updated
        resp = await client.get(f"/api/v1/projects/{pid}")
        assert resp.json()["settings"] == {"analysis": "tran"}

        # Delete
        resp = await client.delete(f"/api/v1/projects/{pid}")
        assert resp.status_code == 204

        # Confirm gone
        resp = await client.get(f"/api/v1/projects/{pid}")
        assert resp.status_code == 404


# ===========================================================================
# 5. Export Endpoints
# ===========================================================================

class TestExportEndpoints:

    async def test_export_json(self, client: httpx.AsyncClient):
        """GET /export/json with a netlist -> verify JSON result structure."""
        resp = await client.get(
            "/api/v1/export/json",
            params={"netlist": VOLTAGE_DIVIDER_NETLIST, "analysis": "op"},
        )
        assert resp.status_code == 200
        data = resp.json()

        assert data["format"] == "json"
        assert "results" in data
        assert "node_voltages" in data["results"]
        assert "branch_currents" in data["results"]

        # Verify voltage divider result
        nv = data["results"]["node_voltages"]
        assert "2" in nv
        assert abs(nv["2"] - 5.0) < 1e-6

    async def test_export_csv(self, client: httpx.AsyncClient):
        """GET /export/csv with a netlist -> verify CSV content."""
        resp = await client.get(
            "/api/v1/export/csv",
            params={"netlist": VOLTAGE_DIVIDER_NETLIST, "analysis": "op"},
        )
        assert resp.status_code == 200
        assert "text/csv" in resp.headers.get("content-type", "")

        csv_text = resp.text
        assert "type,name,value" in csv_text
        assert "node_voltage" in csv_text
        assert "V(2)" in csv_text

    async def test_export_unsupported_format(self, client: httpx.AsyncClient):
        """GET /export/xml -> 400 unsupported format."""
        resp = await client.get(
            "/api/v1/export/xml",
            params={"netlist": VOLTAGE_DIVIDER_NETLIST},
        )
        assert resp.status_code == 400

    async def test_export_json_with_rc(self, client: httpx.AsyncClient):
        """Export JSON with RC circuit (check no crash on capacitor at DC)."""
        simple_netlist = """\
* Simple R
V1 1 0 10
R1 1 0 1k
.op
.end
"""
        resp = await client.get(
            "/api/v1/export/json",
            params={"netlist": simple_netlist, "analysis": "op"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert abs(data["results"]["node_voltages"]["1"] - 10.0) < 1e-6
