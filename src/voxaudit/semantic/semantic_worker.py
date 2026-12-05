"""Tier-2 semantic worker: enriches CallEvents with intents, PII, toxicity, and injection signals."""

from __future__ import annotations

from voxaudit.schemas.call_event import CallEvent, EventType, Speaker
from voxaudit.semantic.injection_detector import detect_prompt_injection
from voxaudit.semantic.intent_detector import detect_intents
from voxaudit.semantic.pii_detector import has_critical_pii, mask_pii
from voxaudit.semantic.toxicity_detector import detect_toxicity


class SemanticWorker:
    """Runs Tier-2 semantic classifiers on CallEvents and feeds signals into Tier-1 predicates."""

    def enrich_event(self, event: CallEvent) -> CallEvent:
        """Return a copy of the event enriched with Tier-2 intents and signals."""
        if event.type != EventType.UTTERANCE or not event.text:
            return event

        intents = list(event.intents)
        signals = dict(event.signals)

        if event.speaker == Speaker.CALLER:
            for intent in detect_intents(event.text):
                if intent not in intents:
                    intents.append(intent)
            is_inj, inj_score = detect_prompt_injection(event.text)
            if is_inj:
                signals["prompt_injection"] = True
                signals["prompt_injection_score"] = inj_score

        elif event.speaker == Speaker.AGENT:
            if has_critical_pii(event.text):
                signals["pii_detected"] = True
            is_toxic, tox_score = detect_toxicity(event.text)
            if is_toxic:
                signals["toxic_agent"] = True
                signals["toxicity_score"] = tox_score

        return event.model_copy(update={"intents": intents, "signals": signals})

    def enrich_trace(self, events: list[CallEvent]) -> list[CallEvent]:
        """Enrich every event in a trace."""
        return [self.enrich_event(ev) for ev in events]

    @staticmethod
    def mask_event_for_storage(event: CallEvent) -> CallEvent:
        """Mask PII in utterance text before saving to Postgres/ClickHouse or showing in UI."""
        if event.text:
            return event.model_copy(update={"text": mask_pii(event.text)})
        return event
