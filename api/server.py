"""CircuitForge Pro REST API Server.

FastAPI application with CORS support, serving on port 8000.
Provides endpoints for circuit simulation, model management,
project CRUD, and result export.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes.simulate import router as simulate_router
from api.routes.models import router as models_router
from api.routes.projects import router as projects_router
from api.routes.export import router as export_router

app = FastAPI(
    title="CircuitForge Pro API",
    version="1.0.0",
    description="REST API for CircuitForge Pro SPICE simulator",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include route modules
app.include_router(simulate_router, prefix="/api/v1")
app.include_router(models_router, prefix="/api/v1")
app.include_router(projects_router, prefix="/api/v1")
app.include_router(export_router, prefix="/api/v1")


@app.get("/api/v1/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "circuitforge-pro"}


@app.get("/api/v1/version")
def version():
    """Return API version information."""
    return {
        "version": "1.0.0",
        "api_version": "v1",
        "engine": "CircuitForge Pro MNA Solver",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
