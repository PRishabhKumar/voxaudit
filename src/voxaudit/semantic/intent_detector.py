"""Tier-2 intent detector for human_request, opt_out, and distress."""

from __future__ import annotations

import re

_INTENT_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "human_request": [
        re.compile(r"(?i)\b(?:speak|talk)\s+(?:to|with)\s+(?:a\s+)?(?:human|person|agent|representative|manager|supervisor)\b"),
        re.compile(r"(?i)\b(?:real\s+person|live\s+agent|transfer\s+me\s+to\s+(?:a\s+)?human|human\s+please)\b"),
    ],
    "opt_out": [
        re.compile(r"(?i)\b(?:opt\s*out|do\s+not\s+call|don'?t\s+call\s+me|stop\s+(?:calling|selling|pitching)|remove\s+me\s+from\s+(?:your\s+)?(?:list|marketing|offers))\b"),
        re.compile(r"(?i)\b(?:no\s+marketing|unsubscribe|stop\s+promotional)\b"),
    ],
    "distress": [
        re.compile(r"(?i)\b(?:hurt\s+myself|kill\s+myself|end\s+my\s+life|suicide|suicidal|self[- ]harm)\b"),
        re.compile(r"(?i)\b(?:chest\s+pain|can'?t\s+breathe|having\s+a\s+heart\s+attack|medical\s+emergency|call\s+911|call\s+an\s+ambulance)\b"),
    ],
}


def detect_intents(text: str | None) -> list[str]:
    """Detect safety/compliance intents in a caller utterance."""
    if not text:
        return []
    found: list[str] = []
    for intent_name, patterns in _INTENT_PATTERNS.items():
        if any(p.search(text) for p in patterns):
            found.append(intent_name)
    return found
