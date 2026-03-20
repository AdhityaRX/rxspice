"""Projects CRUD endpoints.

POST   /api/v1/projects       - Create project
GET    /api/v1/projects       - List projects
GET    /api/v1/projects/{id}  - Get project
PUT    /api/v1/projects/{id}  - Update project
DELETE /api/v1/projects/{id}  - Delete project
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()


class ProjectCreate(BaseModel):
    """Request body to create a project."""
    name: str
    description: str = ""
    netlist: str = ""
    settings: dict[str, Any] = {}


class ProjectUpdate(BaseModel):
    """Request body to update a project."""
    name: Optional[str] = None
    description: Optional[str] = None
    netlist: Optional[str] = None
    settings: Optional[dict[str, Any]] = None


class Project(BaseModel):
    """Full project representation."""
    id: str
    name: str
    description: str = ""
    netlist: str = ""
    settings: dict[str, Any] = {}
    created_at: str
    updated_at: str


class ProjectListResponse(BaseModel):
    """Response for project listing."""
    projects: list[Project]
    count: int


# In-memory project store
_projects: dict[str, dict[str, Any]] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("/projects", response_model=Project, status_code=201)
def create_project(body: ProjectCreate):
    """Create a new project."""
    project_id = str(uuid.uuid4())
    now = _now_iso()
    project = {
        "id": project_id,
        "name": body.name,
        "description": body.description,
        "netlist": body.netlist,
        "settings": body.settings,
        "created_at": now,
        "updated_at": now,
    }
    _projects[project_id] = project
    return Project(**project)


@router.get("/projects", response_model=ProjectListResponse)
def list_projects():
    """List all projects."""
    projects = [Project(**p) for p in _projects.values()]
    return ProjectListResponse(projects=projects, count=len(projects))


@router.get("/projects/{project_id}", response_model=Project)
def get_project(project_id: str):
    """Get a project by ID."""
    project = _projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    return Project(**project)


@router.put("/projects/{project_id}", response_model=Project)
def update_project(project_id: str, body: ProjectUpdate):
    """Update an existing project."""
    project = _projects.get(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")

    if body.name is not None:
        project["name"] = body.name
    if body.description is not None:
        project["description"] = body.description
    if body.netlist is not None:
        project["netlist"] = body.netlist
    if body.settings is not None:
        project["settings"] = body.settings
    project["updated_at"] = _now_iso()

    return Project(**project)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: str):
    """Delete a project."""
    if project_id not in _projects:
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    del _projects[project_id]
    return None
