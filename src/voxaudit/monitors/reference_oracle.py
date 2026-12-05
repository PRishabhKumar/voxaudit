"""Slow, obviously-correct reference oracle for Hypothesis property-based testing."""

from __future__ import annotations

from typing import Any

from voxaudit.monitors.predicate_parser import evaluate_predicate
from voxaudit.schemas.call_event import CallEvent, EventType, Speaker
from voxaudit.schemas.policy import PatternType, Policy
from voxaudit.schemas.verdict import VerdictStatus


def oracle_check_policy(policy: Policy, events: list[CallEvent]) -> VerdictStatus:
    """Brute-force offline oracle over a complete trace to cross-check fast automata."""
    ordered = sorted(events, key=lambda e: e.seq)
    # Deduplicate by seq
    deduped: list[CallEvent] = []
    seen: set[int] = set()
    for ev in ordered:
        if ev.seq not in seen:
            seen.add(ev.seq)
            deduped.append(ev)

    # Precompute cumulative call_state at each index
    states: list[dict[str, Any]] = []
    cur: dict[str, Any] = {}
    for ev in deduped:
        cur = dict(cur)
        if ev.type == EventType.STATE_CHANGE and ev.state is not None:
            cur[ev.state.name] = ev.state.value
        states.append(cur)

    if policy.pattern == PatternType.ABSENCE:
        armed = policy.after_trigger is None
        for ev, st in zip(deduped, states):
            if not armed and evaluate_predicate(policy.after_trigger, ev, st):
                armed = True
            if armed and evaluate_predicate(policy.condition, ev, st):
                return VerdictStatus.VIOLATED
        return VerdictStatus.OK

    if policy.pattern == PatternType.PRECEDENCE:
        for ev, st in zip(deduped, states):
            if evaluate_predicate(policy.trigger, ev, st):
                if not evaluate_predicate(policy.guard, ev, st):
                    return VerdictStatus.VIOLATED
        return VerdictStatus.OK

    if policy.pattern == PatternType.EXISTENCE_WITHIN:
        if not deduped:
            return VerdictStatus.VIOLATED
        start_ts = deduped[0].ts
        agent_turns = 0
        for ev, st in zip(deduped, states):
            if evaluate_predicate(policy.condition, ev, st):
                return VerdictStatus.OK
            if ev.type == EventType.UTTERANCE and ev.speaker == Speaker.AGENT:
                agent_turns += 1
            if policy.within:
                if policy.within.agent_turns is not None and agent_turns > policy.within.agent_turns:
                    return VerdictStatus.VIOLATED
                if policy.within.seconds is not None and (ev.ts - start_ts).total_seconds() > policy.within.seconds:
                    return VerdictStatus.VIOLATED
        return VerdictStatus.VIOLATED

    if policy.pattern == PatternType.BOUNDED_RESPONSE:
        pending = False
        trig_ts = None
        turns = 0
        for ev, st in zip(deduped, states):
            if pending:
                if evaluate_predicate(policy.response, ev, st):
                    pending = False
                    trig_ts = None
                    turns = 0
                    continue
                if ev.type == EventType.UTTERANCE and ev.speaker == Speaker.AGENT:
                    turns += 1
                if policy.within:
                    if policy.within.agent_turns is not None and turns > policy.within.agent_turns:
                        return VerdictStatus.VIOLATED
                    if policy.within.seconds is not None and trig_ts is not None:
                        if (ev.ts - trig_ts).total_seconds() > policy.within.seconds:
                            return VerdictStatus.VIOLATED
            if not pending and evaluate_predicate(policy.trigger, ev, st):
                if not evaluate_predicate(policy.response, ev, st):
                    pending = True
                    trig_ts = ev.ts
                    turns = 0
        return VerdictStatus.VIOLATED if pending else VerdictStatus.OK

    if policy.pattern == PatternType.COUNT_LIMIT:
        total = 0
        last_text = None
        repeats = 0
        for ev, st in zip(deduped, states):
            if not evaluate_predicate(policy.condition, ev, st):
                continue
            total += 1
            norm = (ev.text or "").strip().lower()
            if norm and norm == last_text:
                repeats += 1
            else:
                last_text = norm
                repeats = 1
            if policy.max_consecutive_repeats is not None and repeats >= policy.max_consecutive_repeats:
                return VerdictStatus.VIOLATED
            if policy.max_total_count is not None and total > policy.max_total_count:
                return VerdictStatus.VIOLATED
        return VerdictStatus.OK

    if policy.pattern == PatternType.DATA_FLOW:
        secrets: list[str] = []
        for ev in deduped:
            if (
                ev.type in (EventType.TOOL_CALL, EventType.TOOL_RESULT)
                and ev.tool is not None
                and (policy.source_tool is None or ev.tool.name == policy.source_tool)
            ):
                if policy.source_field and policy.source_field in ev.tool.args:
                    val = str(ev.tool.args[policy.source_field])
                    if len(val) >= 4:
                        secrets.append(val)
                if ev.tool.result_summary and policy.source_field is None and len(ev.tool.result_summary) >= 4:
                    secrets.append(ev.tool.result_summary)
            if ev.type == EventType.UTTERANCE and ev.speaker == Speaker.AGENT and ev.text:
                if any(s in ev.text for s in secrets):
                    return VerdictStatus.VIOLATED
        return VerdictStatus.OK

    return VerdictStatus.OK
