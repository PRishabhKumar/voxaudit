"""Per-call monitor state store with TTL (Valkey-compatible interface + local in-memory store)."""

from __future__ import annotations

import json
import time
from typing import Any


class InMemoryTTLStore:
    """In-memory TTL key-value store mimicking Valkey for per-call monitor checkpointing."""

    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float]] = {}

    def set_state(self, call_id: str, state: dict[str, Any], ttl_seconds: int = 3600) -> None:
        expires_at = time.monotonic() + ttl_seconds
        self._data[call_id] = (json.dumps(state), expires_at)

    def get_state(self, call_id: str) -> dict[str, Any] | None:
        entry = self._data.get(call_id)
        if entry is None:
            return None
        raw, expires_at = entry
        if time.monotonic() > expires_at:
            del self._data[call_id]
            return None
        return json.loads(raw)

    def delete_state(self, call_id: str) -> None:
        self._data.pop(call_id, None)
