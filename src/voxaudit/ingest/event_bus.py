"""Partitioned event bus keyed by call_id (NATS JetStream subject layout + local in-memory bus)."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Callable

from voxaudit.schemas.call_event import CallEvent


def shard_for_call(call_id: str, num_shards: int = 16) -> int:
    """Deterministic shard assignment so all events for a call_id go to the same worker."""
    digest = hashlib.blake2b(call_id.encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(digest, "big") % num_shards


def nats_subject_for_call(call_id: str, num_shards: int = 16) -> str:
    return f"events.raw.{shard_for_call(call_id, num_shards)}"


class InMemoryEventBus:
    """Lightweight in-memory pub/sub mirroring NATS JetStream subjects for local runs & tests."""

    def __init__(self, num_shards: int = 16) -> None:
        self.num_shards = num_shards
        self._subscribers: dict[str, list[Callable[[CallEvent], None]]] = defaultdict(list)
        self.published_count: int = 0

    def subscribe(self, subject_prefix: str, handler: Callable[[CallEvent], None]) -> None:
        self._subscribers[subject_prefix].append(handler)

    def publish_event(self, event: CallEvent) -> str:
        subject = nats_subject_for_call(event.call_id, self.num_shards)
        self.published_count += 1
        for prefix, handlers in self._subscribers.items():
            if subject.startswith(prefix):
                for h in handlers:
                    h(event)
        return subject
