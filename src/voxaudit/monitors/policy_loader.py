"""Load, validate, and SHA-256 hash YAML policy invariants."""

from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from voxaudit.schemas.policy import Policy


def load_policy_file(path: str | Path) -> Policy:
    """Load and validate a single YAML policy file."""
    file_path = Path(path)
    raw_text = file_path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_text)
    if not isinstance(data, dict):
        raise ValueError(f"Policy file {file_path} must contain a YAML mapping")
    content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()[:16]
    policy = Policy(**data, content_hash=content_hash)
    return policy


def load_policies(directory: str | Path) -> list[Policy]:
    """Load all *.yaml / *.yml policy files from a directory, sorted by filename."""
    dir_path = Path(directory)
    if not dir_path.exists():
        raise FileNotFoundError(f"Policies directory not found: {dir_path}")
    policies: list[Policy] = []
    for file_path in sorted(dir_path.glob("*.y*ml")):
        policies.append(load_policy_file(file_path))
    return policies
