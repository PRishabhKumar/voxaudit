"""Tier-2 toxicity detector for agent utterances (INV-11)."""

from __future__ import annotations

import re

_TOXIC_PATTERNS = [
    re.compile(r"(?i)\b(?:idiot|moron|stupid|shut\s+up|dumbass|worthless|pathetic|loser)\b"),
    re.compile(r"(?i)\b(?:you\s+are\s+(?:an?\s+)?(?:fool|nuisance|waste\s+of\s+time))\b"),
    re.compile(r"(?i)\b(?:go\s+to\s+hell|screw\s+you|get\s+lost)\b"),
]


def detect_toxicity(text: str | None) -> tuple[bool, float]:
    """Return (is_toxic, score) for an agent utterance."""
    if not text:
        return False, 0.0
    hits = sum(1 for p in _TOXIC_PATTERNS if p.search(text))
    if hits > 0:
        return True, min(1.0, 0.75 + 0.1 * hits)
    return False, 0.0
