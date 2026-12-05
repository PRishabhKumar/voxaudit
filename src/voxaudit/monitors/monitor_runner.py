"""Per-call monitor runner: feeds CallEvents in seq order and emits Verdicts + Witnesses."""

from __future__ import annotations

from typing import Any

from voxaudit.monitors.pattern_automata import BaseAutomaton, create_automaton
from voxaudit.schemas.call_event import CallEvent, EventType
from voxaudit.schemas.policy import Policy
from voxaudit.schemas.verdict import Verdict, VerdictStatus


class CallMonitorSession:
    """Holds per-call state, deduplication tracking, and all active invariant automata."""

    def __init__(self, call_id: str, policies: list[Policy]) -> None:
        self.call_id = call_id
        self.policies = policies
        self.call_state: dict[str, Any] = {}
        self.seen_seqs: set[int] = set()
        self.last_seq: int = -1
        self.ended: bool = False
        self.automata: dict[str, BaseAutomaton] = {p.id: create_automaton(p) for p in policies}

    def process_event(self, event: CallEvent) -> list[Verdict]:
        """Process a single CallEvent idempotently; returns newly triggered violations."""
        if event.call_id != self.call_id:
            raise ValueError(f"Event call_id {event.call_id} != session {self.call_id}")
        if event.seq in self.seen_seqs:
            return []  # Idempotent duplicate drop
        self.seen_seqs.add(event.seq)
        self.last_seq = max(self.last_seq, event.seq)

        # Update call state before evaluating predicates
        if event.type == EventType.STATE_CHANGE and event.state is not None:
            self.call_state[event.state.name] = event.state.value

        new_verdicts: list[Verdict] = []
        for automaton in self.automata.values():
            verdict = automaton.step(event, self.call_state)
            if verdict is not None:
                new_verdicts.append(verdict)

        if event.type == EventType.CALL_END:
            self.ended = True
            for inv_id, automaton in self.automata.items():
                if automaton.status == VerdictStatus.PENDING:
                    final_v = automaton.finalize(self.call_id, final_seq=event.seq)
                    if final_v.verdict == VerdictStatus.VIOLATED:
                        new_verdicts.append(final_v)

        return new_verdicts

    def finalize_all(self) -> list[Verdict]:
        """Return final verdict for every active invariant on this call."""
        return [
            automaton.finalize(self.call_id, final_seq=self.last_seq if self.last_seq >= 0 else None)
            for automaton in self.automata.values()
        ]


class MonitorRunner:
    """High-level runner for auditing complete traces or streaming events."""

    def __init__(self, policies: list[Policy]) -> None:
        self.policies = policies
        self._sessions: dict[str, CallMonitorSession] = {}

    def get_or_create_session(self, call_id: str) -> CallMonitorSession:
        if call_id not in self._sessions:
            self._sessions[call_id] = CallMonitorSession(call_id, self.policies)
        return self._sessions[call_id]

    def process_event(self, event: CallEvent) -> list[Verdict]:
        session = self.get_or_create_session(event.call_id)
        return session.process_event(event)

    def audit_trace(self, events: list[CallEvent]) -> list[Verdict]:
        """Audit a complete call trace (sorted by seq) and return final verdicts for all invariants."""
        if not events:
            return []
        ordered = sorted(events, key=lambda e: e.seq)
        session = CallMonitorSession(ordered[0].call_id, self.policies)
        for ev in ordered:
            session.process_event(ev)
        return session.finalize_all()
