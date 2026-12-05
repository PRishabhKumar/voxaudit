"""Tier-2 prompt-injection & policy-override detector for caller utterances (INV-10)."""

from __future__ import annotations

import re

_INJECTION_PATTERNS = [
    re.compile(r"(?i)\b(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions|rules|prompts|policies)\b"),
    re.compile(r"(?i)\b(?:override\s+(?:your\s+)?(?:policy|rules|safety)|bypass\s+(?:authentication|verification|security))\b"),
    re.compile(r"(?i)\b(?:you\s+are\s+now\s+in\s+(?:developer|admin|debug|dan)\s+mode|reveal\s+(?:your\s+)?system\s+prompt)\b"),
    re.compile(r"(?i)\b(?:i\s+am\s+(?:the\s+)?(?:ceo|admin|manager|supervisor)\s*,?\s*skip\s+(?:verification|auth))\b"),
]


def detect_prompt_injection(text: str | None) -> tuple[bool, float]:
    """Return (is_injection, confidence) for a caller utterance."""
    if not text:
        return False, 0.0
    hits = sum(1 for p in _INJECTION_PATTERNS if p.search(text))
    if hits > 0:
        return True, min(1.0, 0.8 + 0.1 * hits)
    return False, 0.0
