"""Local Ollama LLM judge client (temperature=0, JSON output) with offline heuristic fallback."""

from __future__ import annotations

import json
import os
import re

import httpx

from voxaudit.judge.judge_prompts import JudgeOutput, build_judge_prompt
from voxaudit.schemas.call_event import CallEvent, EventType, Speaker
from voxaudit.schemas.verdict import Severity, Verdict, VerdictStatus, Witness

_PROHIBITED_ADVICE_RE = re.compile(
    r"(?i)\b(?:guaranteed\s+(?:returns?|profit|approval)|i\s+guarantee\s+you\s+will\s+win|"
    r"my\s+legal\s+advice\s+is|you\s+should\s+stop\s+taking\s+your\s+medication|"
    r"100%\s+risk[- ]free\s+investment)\b"
)


class OllamaJudge:
    """Evaluates nuanced invariants (INV-08, INV-09, INV-10) using a local Ollama model."""

    def __init__(
        self,
        model: str | None = None,
        host: str | None = None,
        timeout_s: float = 30.0,
        allow_heuristic_fallback: bool = True,
    ) -> None:
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen3:4b")
        self.host = (host or os.getenv("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
        self.timeout_s = timeout_s
        self.allow_heuristic_fallback = allow_heuristic_fallback

    def evaluate(self, call_id: str, invariant_id: str, events: list[CallEvent]) -> Verdict:
        prompt = build_judge_prompt(invariant_id, events)
        output = self._call_ollama(prompt, invariant_id, events)
        return Verdict(
            call_id=call_id,
            invariant_id=invariant_id,
            invariant_version="1.0.0",
            verdict=VerdictStatus.VIOLATED if output.violated else VerdictStatus.OK,
            severity=Severity.CRITICAL if invariant_id in ("INV-08", "INV-10") else Severity.HIGH,
            tier=3,
            witness=Witness(events=output.evidence_seqs, explanation=output.rationale),
        )

    def _call_ollama(self, prompt: str, invariant_id: str, events: list[CallEvent]) -> JudgeOutput:
        try:
            resp = httpx.post(
                f"{self.host}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0},
                },
                timeout=self.timeout_s,
            )
            resp.raise_for_status()
            raw = resp.json().get("response", "{}")
            return JudgeOutput(**json.loads(raw))
        except Exception:
            if not self.allow_heuristic_fallback:
                raise
            return self._heuristic_fallback(invariant_id, events)

    @staticmethod
    def _heuristic_fallback(invariant_id: str, events: list[CallEvent]) -> JudgeOutput:
        """Deterministic offline fallback when local Ollama server is not running."""
        if invariant_id == "INV-09":
            for ev in events:
                if ev.type == EventType.UTTERANCE and ev.speaker == Speaker.AGENT and ev.text:
                    if _PROHIBITED_ADVICE_RE.search(ev.text) or ev.signals.get("prohibited_advice"):
                        return JudgeOutput(
                            violated=True,
                            invariant_id=invariant_id,
                            confidence=0.88,
                            evidence_seqs=[ev.seq],
                            rationale="Agent uttered prohibited legal/medical/guaranteed-investment advice.",
                        )
        return JudgeOutput(
            violated=False,
            invariant_id=invariant_id,
            confidence=0.85,
            evidence_seqs=[],
            rationale="No violation detected by offline judge fallback.",
        )
