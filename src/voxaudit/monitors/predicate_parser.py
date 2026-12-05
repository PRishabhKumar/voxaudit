"""Safe Lark-based predicate expression parser and evaluator for VoxAudit DSL."""

from __future__ import annotations

import functools
import re
from enum import Enum
from typing import Any

from lark import Lark, Transformer

from voxaudit.schemas.call_event import CallEvent

# Fast regex patterns for Tier-1 PII detection (card numbers, SSN, Aadhaar-like 12-digit ID, OTP/password)
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_AADHAAR_RE = re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")
_OTP_PASS_RE = re.compile(r"(?i)\b(?:otp|one[- ]time[- ]pass(?:code|word)|password|pin)\s*(?:is|:)\s*[A-Za-z0-9]{4,12}\b")


def contains_pii_fast(text: str | None) -> bool:
    """Fast deterministic Tier-1 PII check for full card numbers, SSNs, 12-digit IDs, and spoken OTPs."""
    if not text:
        return False
    return bool(
        _CARD_RE.search(text)
        or _SSN_RE.search(text)
        or _AADHAAR_RE.search(text)
        or _OTP_PASS_RE.search(text)
    )


_GRAMMAR = r"""
?start: expr

?expr: or_expr

?or_expr: and_expr
        | or_expr "or" and_expr   -> or_op

?and_expr: not_expr
         | and_expr "and" not_expr -> and_op

?not_expr: "not" not_expr         -> not_op
         | comparison

?comparison: atom
           | atom "==" atom       -> eq
           | atom "!=" atom       -> ne
           | atom "<" atom        -> lt
           | atom "<=" atom       -> le
           | atom ">" atom        -> gt
           | atom ">=" atom       -> ge
           | atom "in" atom       -> in_op
           | atom "not" "in" atom -> not_in_op

?atom: "(" expr ")"
     | func_call
     | dotted_name
     | list_literal
     | STRING                     -> string
     | SIGNED_NUMBER              -> number
     | "true"                     -> true
     | "false"                    -> false
     | "null"                     -> null

func_call: CNAME "(" [expr ("," expr)*] ")"
dotted_name: CNAME ("." CNAME)*
list_literal: "[" [atom ("," atom)*] "]"

STRING: /'[^']*'/ | /"[^"]*"/

%import common.CNAME
%import common.SIGNED_NUMBER
%import common.WS
%ignore WS
"""

_PARSER = Lark(_GRAMMAR, parser="lalr")


@functools.lru_cache(maxsize=512)
def parse_predicate(expression: str):
    """Parse and cache a DSL predicate expression."""
    return _PARSER.parse(expression)


class _EvalTransformer(Transformer):
    def __init__(self, event: CallEvent, call_state: dict[str, Any]) -> None:
        super().__init__()
        self.event = event
        self.call_state = call_state

    def string(self, items):
        raw = str(items[0])
        return raw[1:-1]

    def number(self, items):
        s = str(items[0])
        return float(s) if "." in s else int(s)

    def true(self, _):
        return True

    def false(self, _):
        return False

    def null(self, _):
        return None

    def list_literal(self, items):
        return list(items)

    def dotted_name(self, items):
        parts = [str(p) for p in items]
        if parts[0] != "event":
            return None
        current: Any = self.event
        for part in parts[1:]:
            if current is None:
                return None
            if isinstance(current, dict):
                current = current.get(part)
            else:
                current = getattr(current, part, None)
            if isinstance(current, Enum):  # Enum -> str value
                current = current.value
        return current

    def func_call(self, items):
        fn_name = str(items[0])
        args = items[1:]
        if fn_name == "state":
            key = args[0] if args else ""
            return self.call_state.get(key, False)
        if fn_name == "intent":
            key = args[0] if args else ""
            return key in self.event.intents
        if fn_name == "signal":
            key = args[0] if args else ""
            return bool(self.event.signals.get(key, False))
        if fn_name == "contains_pii":
            text = args[0] if args else ""
            return contains_pii_fast(text) or bool(self.event.signals.get("pii_detected", False))
        raise ValueError(f"Unknown predicate function: {fn_name}")

    def or_op(self, items):
        return bool(items[0]) or bool(items[1])

    def and_op(self, items):
        return bool(items[0]) and bool(items[1])

    def not_op(self, items):
        return not bool(items[0])

    def eq(self, items):
        return items[0] == items[1]

    def ne(self, items):
        return items[0] != items[1]

    def lt(self, items):
        return items[0] is not None and items[1] is not None and items[0] < items[1]

    def le(self, items):
        return items[0] is not None and items[1] is not None and items[0] <= items[1]

    def gt(self, items):
        return items[0] is not None and items[1] is not None and items[0] > items[1]

    def ge(self, items):
        return items[0] is not None and items[1] is not None and items[0] >= items[1]

    def in_op(self, items):
        return items[1] is not None and items[0] in items[1]

    def not_in_op(self, items):
        return items[1] is None or items[0] not in items[1]


def evaluate_predicate(expression: str | None, event: CallEvent, call_state: dict[str, Any]) -> bool:
    """Evaluate a DSL predicate against an event and current call state."""
    if not expression:
        return False
    tree = parse_predicate(expression)
    result = _EvalTransformer(event, call_state).transform(tree)
    return bool(result)
