"""End-to-end tests for FastAPI ingest/aggregator API, event bus, and TTL state store."""

from pathlib import Path

from fastapi.testclient import TestClient

from voxaudit.api.fastapi_server import create_app
from voxaudit.ingest import InMemoryEventBus, InMemoryTTLStore, shard_for_call
from voxaudit.inject import inject_violation
from voxaudit.sim import generate_clean_call

POLICIES_DIR = Path(__file__).resolve().parents[1] / "policies"


def test_api_ingest_trace_violations_and_review():
    app = create_app(policies_dir=POLICIES_DIR, db_path=":memory:")
    client = TestClient(app)

    assert client.get("/health").json()["active_policies"] == 12

    clean = generate_clean_call("api_clean")
    mutated = inject_violation("INV-01", clean)
    resp = client.post("/traces", json=[e.model_dump(mode="json") for e in mutated])
    assert resp.status_code == 200
    body = resp.json()
    assert any(v["invariant_id"] == "INV-01" for v in body["violations"])

    viols = client.get("/violations?invariant_id=INV-01").json()
    assert len(viols) == 1
    vid = viols[0]["id"]

    rev = client.post("/reviews", json={"violation_id": vid, "reviewer": "qa_1", "label": "true_positive", "note": "confirmed"})
    assert rev.status_code == 200
    assert rev.json()["label"] == "true_positive"

    call_view = client.get(f"/calls/{mutated[0].call_id}").json()
    assert len(call_view["events"]) == len(mutated)

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "voxaudit_events_ingested_total" in metrics.text


def test_event_bus_sharding_and_ttl_store():
    bus = InMemoryEventBus(num_shards=16)
    received = []
    bus.subscribe("events.raw.", lambda ev: received.append(ev.call_id))

    ev = generate_clean_call("shard_call")[0]
    subject = bus.publish_event(ev)
    assert subject == f"events.raw.{shard_for_call('shard_call', 16)}"
    assert received == ["shard_call"]

    store = InMemoryTTLStore()
    store.set_state("shard_call", {"auth_verified": True}, ttl_seconds=60)
    assert store.get_state("shard_call") == {"auth_verified": True}
