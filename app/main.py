"""FastAPI application entrypoint for the Customer Complaint Resolution System."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import SessionLocal, init_db
from app.routes import analytics, complaints
from app.services.analyzer import load_model
from app.services.seed import seed_routing_rules, seed_sample_complaints

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    load_model()
    with SessionLocal() as db:
        seed_routing_rules(db)
        seed_sample_complaints(db)
    yield


app = FastAPI(
    title="ResolveIQ — Customer Complaint Resolution System",
    description="Analyzes customer conversations, classifies category & urgency, detects issues, and routes tickets to the appropriate support team.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(complaints.router)
app.include_router(analytics.router)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index():
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "ResolveIQ API running. Visit /docs for OpenAPI documentation."}
