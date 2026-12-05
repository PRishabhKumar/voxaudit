"""FastAPI Ingest & Verdict Aggregator API with Prometheus metrics."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from pydantic import BaseModel

from voxaudit.api.storage import AuditStorage
from voxaudit.monitors.monitor_runner import MonitorRunner
from voxaudit.monitors.policy_loader import load_policies
from voxaudit.schemas.call_event import CallEvent
from voxaudit.semantic.semantic_worker import SemanticWorker

EVENTS_INGESTED = Counter("voxaudit_events_ingested_total", "Total call events ingested")
VIOLATIONS_DETECTED = Counter(
    "voxaudit_violations_total",
    "Total invariant violations detected",
    ["invariant_id", "severity", "tier"],
)


class ReviewRequest(BaseModel):
    violation_id: int
    reviewer: str
    label: str  # "true_positive" or "false_positive"
    note: str = ""


def create_app(
    policies_dir: str | Path | None = None,
    db_path: str | Path | None = None,
) -> FastAPI:
    p_dir = Path(policies_dir or os.getenv("VOXAUDIT_POLICIES_DIR", "policies"))
    policies = load_policies(p_dir) if p_dir.exists() else []
    storage = AuditStorage(db_path or os.getenv("VOXAUDIT_SQLITE_PATH", "./data/voxaudit.db"))
    semantic_worker = SemanticWorker()
    runner = MonitorRunner(policies)

    api = FastAPI(title="VoxAudit API", version="1.0.0")
    api.state.storage = storage
    api.state.runner = runner
    api.state.policies = policies

    @api.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "active_policies": len(policies)}

    @api.get("/policies")
    def get_policies() -> list[dict[str, Any]]:
        return [p.model_dump() for p in policies]

    @api.post("/events")
    def ingest_event(event: CallEvent) -> dict[str, Any]:
        EVENTS_INGESTED.inc()
        enriched = semantic_worker.enrich_event(event)
        storage.save_event(enriched)
        verdicts = runner.process_event(enriched)
        for v in verdicts:
            storage.save_verdict(v)
            VIOLATIONS_DETECTED.labels(
                invariant_id=v.invariant_id,
                severity=v.severity.value,
                tier=str(v.tier),
            ).inc()
        return {
            "accepted": True,
            "call_id": event.call_id,
            "seq": event.seq,
            "new_violations": [v.model_dump() for v in verdicts],
        }

    @api.post("/traces")
    def ingest_trace(events: list[CallEvent]) -> dict[str, Any]:
        if not events:
            raise HTTPException(status_code=400, detail="Trace cannot be empty")
        enriched = semantic_worker.enrich_trace(events)
        for ev in enriched:
            EVENTS_INGESTED.inc()
            storage.save_event(ev)
        verdicts = runner.audit_trace(enriched)
        violations = [v for v in verdicts if v.verdict.value == "VIOLATED"]
        for v in violations:
            storage.save_verdict(v)
            VIOLATIONS_DETECTED.labels(
                invariant_id=v.invariant_id,
                severity=v.severity.value,
                tier=str(v.tier),
            ).inc()
        return {
            "call_id": events[0].call_id,
            "events_processed": len(events),
            "violations": [v.model_dump() for v in violations],
        }

    @api.get("/violations")
    def list_violations(
        severity: str | None = None,
        invariant_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        return storage.list_violations(severity=severity, invariant_id=invariant_id, limit=limit)

    @api.get("/calls/{call_id}")
    def get_call(call_id: str) -> dict[str, Any]:
        events = storage.get_call_events(call_id)
        if not events:
            raise HTTPException(status_code=404, detail="Call not found")
        return {
            "call_id": call_id,
            "events": events,
            "violations": storage.get_call_violations(call_id),
        }

    @api.post("/reviews")
    def submit_review(req: ReviewRequest) -> dict[str, Any]:
        if req.label not in ("true_positive", "false_positive"):
            raise HTTPException(status_code=400, detail="label must be true_positive or false_positive")
        return storage.add_review(req.violation_id, req.reviewer, req.label, req.note)

    @api.get("/metrics")
    def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return api


app = create_app()
