"""Locust synthetic load test for 100,000 calls/day (~1.2 calls/s) and 10x burst (~12 calls/s).

Run with:
    locust -f src/voxaudit/sim/locust_load_test.py --host http://localhost:8000
"""

from __future__ import annotations

try:
    from locust import HttpUser, between, task
except ImportError:  # Allow importing module without locust installed
    HttpUser = object  # type: ignore[misc, assignment]

    def between(a, b):  # type: ignore[no-redef]
        return 1

    def task(weight=1):  # type: ignore[no-redef]
        def deco(fn):
            return fn
        return deco

from voxaudit.sim.trace_generator import generate_clean_call


class VoxAuditLoadUser(HttpUser):
    wait_time = between(0.5, 1.5)

    @task(10)
    def send_clean_call_trace(self) -> None:
        events = generate_clean_call()
        payload = [e.model_dump(mode="json") for e in events]
        self.client.post("/traces", json=payload)
