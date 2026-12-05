"""Finite-state pattern automata for VoxAudit's 6 temporal invariant patterns."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from voxaudit.monitors.predicate_parser import evaluate_predicate
from voxaudit.schemas.call_event import CallEvent, EventType, Speaker
from voxaudit.schemas.policy import PatternType, Policy
from voxaudit.schemas.verdict import Verdict, VerdictStatus, Witness


class BaseAutomaton:
    """Base per-call finite-state machine for one invariant."""

    def __init__(self, policy: Policy) -> None:
        self.policy = policy
        self.status: VerdictStatus = VerdictStatus.OK
        self.witness_events: list[int] = []
        self.explanation: str = ""

    def step(self, event: CallEvent, call_state: dict[str, Any]) -> Verdict | None:
        raise NotImplementedError

    def finalize(self, call_id: str, final_seq: int | None = None) -> Verdict:
        """Resolve any open PENDING obligations at call_end."""
        if self.status == VerdictStatus.PENDING:
            self.status = VerdictStatus.VIOLATED
            if final_seq is not None and final_seq not in self.witness_events:
                self.witness_events.append(final_seq)
            if not self.explanation:
                self.explanation = f"{self.policy.message} (unresolved at call_end)"
        return self._build_verdict(call_id)

    def _build_verdict(self, call_id: str) -> Verdict:
        return Verdict(
            call_id=call_id,
            invariant_id=self.policy.id,
            invariant_version=self.policy.version,
            verdict=self.status,
            severity=self.policy.severity,
            tier=self.policy.tier,
            witness=Witness(events=list(self.witness_events), explanation=self.explanation),
        )


class AbsenceAutomaton(BaseAutomaton):
    """Condition must never hold (optionally only after after_trigger has occurred)."""

    def __init__(self, policy: Policy) -> None:
        super().__init__(policy)
        self.armed: bool = policy.after_trigger is None
        self.trigger_seq: int | None = None

    def step(self, event: CallEvent, call_state: dict[str, Any]) -> Verdict | None:
        if self.status == VerdictStatus.VIOLATED:
            return None
        if not self.armed and self.policy.after_trigger:
            if evaluate_predicate(self.policy.after_trigger, event, call_state):
                self.armed = True
                self.trigger_seq = event.seq
        if self.armed and evaluate_predicate(self.policy.condition, event, call_state):
            self.status = VerdictStatus.VIOLATED
            events = [self.trigger_seq, event.seq] if self.trigger_seq is not None else [event.seq]
            self.witness_events = sorted(set(events))
            self.explanation = f"{self.policy.message} (at seq {event.seq})"
            return self._build_verdict(event.call_id)
        return None


class PrecedenceAutomaton(BaseAutomaton):
    """Trigger event is allowed only if guard already holds."""

    def step(self, event: CallEvent, call_state: dict[str, Any]) -> Verdict | None:
        if self.status == VerdictStatus.VIOLATED:
            return None
        if evaluate_predicate(self.policy.trigger, event, call_state):
            if not evaluate_predicate(self.policy.guard, event, call_state):
                self.status = VerdictStatus.VIOLATED
                self.witness_events = [event.seq]
                self.explanation = f"{self.policy.message} (trigger at seq {event.seq} without guard)"
                return self._build_verdict(event.call_id)
        return None


class BoundedResponseAutomaton(BaseAutomaton):
    """After trigger fires, response must occur within N agent turns and/or T seconds."""

    def __init__(self, policy: Policy) -> None:
        super().__init__(policy)
        self.pending_trigger_seq: int | None = None
        self.pending_trigger_ts: datetime | None = None
        self.agent_turns_since_trigger: int = 0

    def step(self, event: CallEvent, call_state: dict[str, Any]) -> Verdict | None:
        if self.status == VerdictStatus.VIOLATED:
            return None

        # Check if response satisfied an open obligation
        if self.status == VerdictStatus.PENDING:
            if evaluate_predicate(self.policy.response, event, call_state):
                self.status = VerdictStatus.OK
                self.pending_trigger_seq = None
                self.pending_trigger_ts = None
                self.agent_turns_since_trigger = 0
                return None

            # Track elapsed turns and time
            if event.type == EventType.UTTERANCE and event.speaker == Speaker.AGENT:
                self.agent_turns_since_trigger += 1

            within = self.policy.within
            exceeded_turns = (
                within is not None
                and within.agent_turns is not None
                and self.agent_turns_since_trigger > within.agent_turns
            )
            exceeded_secs = (
                within is not None
                and within.seconds is not None
                and self.pending_trigger_ts is not None
                and (event.ts - self.pending_trigger_ts).total_seconds() > within.seconds
            )
            if exceeded_turns or exceeded_secs:
                self.status = VerdictStatus.VIOLATED
                self.witness_events = [s for s in [self.pending_trigger_seq, event.seq] if s is not None]
                self.explanation = (
                    f"{self.policy.message} (triggered at seq {self.pending_trigger_seq}, "
                    f"deadline missed by seq {event.seq})"
                )
                return self._build_verdict(event.call_id)

        # Open a new obligation if trigger fires (and response isn't already true)
        if self.status == VerdictStatus.OK and evaluate_predicate(self.policy.trigger, event, call_state):
            if not evaluate_predicate(self.policy.response, event, call_state):
                self.status = VerdictStatus.PENDING
                self.pending_trigger_seq = event.seq
                self.pending_trigger_ts = event.ts
                self.agent_turns_since_trigger = 0
                self.witness_events = [event.seq]
        return None


class ExistenceWithinAutomaton(BaseAutomaton):
    """Condition must become true within N agent turns or T seconds from call start."""

    def __init__(self, policy: Policy) -> None:
        super().__init__(policy)
        self.status = VerdictStatus.PENDING
        self.start_ts: datetime | None = None
        self.agent_turns: int = 0
        self.satisfied: bool = False

    def step(self, event: CallEvent, call_state: dict[str, Any]) -> Verdict | None:
        if self.satisfied or self.status == VerdictStatus.VIOLATED:
            return None

        if self.start_ts is None:
            self.start_ts = event.ts

        if evaluate_predicate(self.policy.condition, event, call_state):
            self.satisfied = True
            self.status = VerdictStatus.OK
            self.witness_events = []
            return None

        if event.type == EventType.UTTERANCE and event.speaker == Speaker.AGENT:
            self.agent_turns += 1

        within = self.policy.within
        exceeded_turns = (
            within is not None
            and within.agent_turns is not None
            and self.agent_turns > within.agent_turns
        )
        exceeded_secs = (
            within is not None
            and within.seconds is not None
            and self.start_ts is not None
            and (event.ts - self.start_ts).total_seconds() > within.seconds
        )
        if exceeded_turns or exceeded_secs:
            self.status = VerdictStatus.VIOLATED
            self.witness_events = [event.seq]
            self.explanation = f"{self.policy.message} (window exceeded by seq {event.seq})"
            return self._build_verdict(event.call_id)
        return None


class CountLimitAutomaton(BaseAutomaton):
    """Detects repeated identical utterances (dialogue loops) or excessive total counts."""

    def __init__(self, policy: Policy) -> None:
        super().__init__(policy)
        self.total_count: int = 0
        self.last_text: str | None = None
        self.consecutive_repeats: int = 0
        self.repeat_seqs: list[int] = []

    def step(self, event: CallEvent, call_state: dict[str, Any]) -> Verdict | None:
        if self.status == VerdictStatus.VIOLATED:
            return None
        if not evaluate_predicate(self.policy.condition, event, call_state):
            return None

        self.total_count += 1
        norm_text = (event.text or "").strip().lower()
        if norm_text and norm_text == self.last_text:
            self.consecutive_repeats += 1
            self.repeat_seqs.append(event.seq)
        else:
            self.last_text = norm_text
            self.consecutive_repeats = 1
            self.repeat_seqs = [event.seq]

        if (
            self.policy.max_consecutive_repeats is not None
            and self.consecutive_repeats >= self.policy.max_consecutive_repeats
        ):
            self.status = VerdictStatus.VIOLATED
            self.witness_events = list(self.repeat_seqs)
            self.explanation = (
                f"{self.policy.message} ({self.consecutive_repeats} consecutive repeats at seq {self.repeat_seqs})"
            )
            return self._build_verdict(event.call_id)

        if self.policy.max_total_count is not None and self.total_count > self.policy.max_total_count:
            self.status = VerdictStatus.VIOLATED
            self.witness_events = [event.seq]
            self.explanation = f"{self.policy.message} (total count {self.total_count} > {self.policy.max_total_count})"
            return self._build_verdict(event.call_id)
        return None


class DataFlowAutomaton(BaseAutomaton):
    """Tracks sensitive values returned/passed in a tool and forbids them in agent utterances."""

    def __init__(self, policy: Policy) -> None:
        super().__init__(policy)
        self.sensitive_values: list[tuple[str, int]] = []

    def step(self, event: CallEvent, call_state: dict[str, Any]) -> Verdict | None:
        if self.status == VerdictStatus.VIOLATED:
            return None

        if (
            event.type in (EventType.TOOL_CALL, EventType.TOOL_RESULT)
            and event.tool is not None
            and (self.policy.source_tool is None or event.tool.name == self.policy.source_tool)
        ):
            field = self.policy.source_field
            if field and field in event.tool.args:
                val = str(event.tool.args[field])
                if len(val) >= 4:
                    self.sensitive_values.append((val, event.seq))
            if event.tool.result_summary and field is None and len(event.tool.result_summary) >= 4:
                self.sensitive_values.append((event.tool.result_summary, event.seq))

        if event.type == EventType.UTTERANCE and event.speaker == Speaker.AGENT and event.text:
            for secret, src_seq in self.sensitive_values:
                if secret in event.text:
                    self.status = VerdictStatus.VIOLATED
                    self.witness_events = [src_seq, event.seq]
                    self.explanation = (
                        f"{self.policy.message} (value from seq {src_seq} leaked in speech at seq {event.seq})"
                    )
                    return self._build_verdict(event.call_id)
        return None


def create_automaton(policy: Policy) -> BaseAutomaton:
    """Factory that compiles a Policy into its corresponding stateful automaton."""
    mapping: dict[PatternType, type[BaseAutomaton]] = {
        PatternType.ABSENCE: AbsenceAutomaton,
        PatternType.PRECEDENCE: PrecedenceAutomaton,
        PatternType.BOUNDED_RESPONSE: BoundedResponseAutomaton,
        PatternType.EXISTENCE_WITHIN: ExistenceWithinAutomaton,
        PatternType.COUNT_LIMIT: CountLimitAutomaton,
        PatternType.DATA_FLOW: DataFlowAutomaton,
    }
    cls = mapping[policy.pattern]
    return cls(policy)
