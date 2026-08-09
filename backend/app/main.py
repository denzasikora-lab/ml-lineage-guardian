from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .agent_context import agent_context_status
from .datahub import core_status, resolve_lineage, risk_resolution
from .models import ChangeRequest, WritebackRequest
from .risk_engine import evaluate_change

app = FastAPI(
    title="ML Lineage Guardian API",
    version="1.0.0",
    description="Answers what will break because of a data-contract change and how to fix it.",
)

origins = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

SCANS: dict[str, dict] = {}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "ml-lineage-guardian-api", "datahub_core": core_status()}


@app.get("/api/datahub/status")
def datahub_status() -> dict:
    return {"core": core_status(), "agent_context_kit": agent_context_status()}


@app.get("/api/agent-context/status")
def context_status(verify_connection: bool = False) -> dict:
    return agent_context_status(verify_connection=verify_connection)


@app.post("/api/demo/reset")
def reset_demo() -> dict:
    return {"scenario": "baseline", "message": "Known-safe lineage fixture restored."}


@app.post("/api/demo/breaking-change")
def simulate_breaking_change() -> dict:
    return {
        "scenario": "freshness-slo-breach",
        "change": ChangeRequest().model_dump(),
        "message": "A source freshness breach was injected: payment authorizations are 132 minutes late. Run a scan to see exactly what breaks.",
    }


@app.post("/api/scans")
def create_scan(change: ChangeRequest) -> dict:
    resolution = resolve_lineage(change.source_asset)
    report = evaluate_change(change, resolution=risk_resolution(resolution))
    SCANS[report["scan_id"]] = report
    return report


@app.get("/api/scans/{scan_id}")
def get_scan(scan_id: str) -> dict:
    report = SCANS.get(scan_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Scan not found. Start a scan first.")
    return report


@app.post("/api/writeback")
def prepare_writeback(request: WritebackRequest) -> dict:
    report = SCANS.get(request.scan_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Scan not found. Start a scan first.")
    if not request.dry_run:
        raise HTTPException(status_code=409, detail="Live write-back is deliberately disabled. Review the dry-run payload, then enable it through a scoped DataHub service account integration.")
    finding = report["finding"]
    return {
        "dry_run": True,
        "destination": request.destination,
        "payload": {
            "finding_id": finding["finding_id"],
            "severity": finding["severity"].upper(),
            "summary": finding["what_breaks"][0]["failure"] if finding["what_breaks"] else "No breakage detected.",
            "lineage_path": finding["lineage_path"],
            "remediation": finding["remediation"],
        },
    }
