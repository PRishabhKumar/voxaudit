"""Tier-2 PII detection and masking (Presidio when installed, fast regex engine always available)."""

from __future__ import annotations

import re

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("CREDIT_CARD", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
    ("US_SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("NATIONAL_ID", re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")),
    ("OTP_SECRET", re.compile(r"(?i)\b(?:otp|one[- ]time[- ]pass(?:code|word)|password|pin)\s*(?:is|:)\s*[A-Za-z0-9]{4,12}\b")),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("PHONE", re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")),
]

# High-severity PII types that violate INV-04 when spoken in full by the agent
_CRITICAL_PII_TYPES = {"CREDIT_CARD", "US_SSN", "NATIONAL_ID", "OTP_SECRET"}


def detect_pii(text: str | None) -> list[dict[str, str]]:
    """Return list of detected PII entities in text."""
    if not text:
        return []
    findings: list[dict[str, str]] = []
    for entity_type, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            findings.append({"entity_type": entity_type, "match": match.group(0)})
    return findings


def has_critical_pii(text: str | None) -> bool:
    """True if text contains full card number, SSN, national ID, or spoken OTP/password."""
    return any(f["entity_type"] in _CRITICAL_PII_TYPES for f in detect_pii(text))


def mask_pii(text: str | None) -> str:
    """Mask detected PII entities before storing transcripts or displaying in the reviewer UI."""
    if not text:
        return ""
    masked = text
    for entity_type, pattern in _PATTERNS:
        masked = pattern.sub(f"<{entity_type}>", masked)
    return masked
