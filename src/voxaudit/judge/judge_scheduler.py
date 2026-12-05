"""Priority-queued Tier-3 judge scheduler with daily budget and backpressure."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field

from voxaudit.schemas.call_event import CallEvent
from voxaudit.schemas.verdict import Severity

# Lower number = higher priority in Python's min-heap
_PRIORITY_MAP = {
    Severity.CRITICAL: 1,
    Severity.HIGH: 2,
    Severity.MEDIUM: 3,
    Severity.LOW: 4,
}


@dataclass(order=True)
class JudgeJob:
    priority: int
    call_id: str = field(compare=False)
    invariant_id: str = field(compare=False)
    events: list[CallEvent] = field(compare=False)
    reason: str = field(default="flagged", compare=False)


class JudgeScheduler:
    """Bounded priority queue that enforces the daily Tier-3 LLM judge budget."""

    def __init__(self, daily_budget: int = 2000, max_queue_size: int = 5000) -> None:
        self.daily_budget = daily_budget
        self.max_queue_size = max_queue_size
        self.used_today: int = 0
        self.dropped_count: int = 0
        self._heap: list[JudgeJob] = []

    def enqueue(
        self,
        call_id: str,
        invariant_id: str,
        events: list[CallEvent],
        severity: Severity = Severity.MEDIUM,
        reason: str = "flagged",
    ) -> bool:
        priority = _PRIORITY_MAP.get(severity, 4)
        if reason == "random_sample":
            priority = 5
        job = JudgeJob(
            priority=priority,
            call_id=call_id,
            invariant_id=invariant_id,
            events=events,
            reason=reason,
        )
        if len(self._heap) >= self.max_queue_size:
            # Drop lowest priority item if incoming job has higher priority
            worst = max(self._heap, key=lambda j: j.priority)
            if job.priority < worst.priority:
                self._heap.remove(worst)
                heapq.heapify(self._heap)
                heapq.heappush(self._heap, job)
                self.dropped_count += 1
                return True
            self.dropped_count += 1
            return False
        heapq.heappush(self._heap, job)
        return True

    def next_job(self) -> JudgeJob | None:
        """Pop the highest-priority job if daily budget remains."""
        if not self._heap or self.used_today >= self.daily_budget:
            return None
        self.used_today += 1
        return heapq.heappop(self._heap)

    @property
    def pending_count(self) -> int:
        return len(self._heap)

    @property
    def remaining_budget(self) -> int:
        return max(0, self.daily_budget - self.used_today)
