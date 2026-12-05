"""Z3 SMT-based offline policy verifier: consistency, redundancy, and trigger reachability."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from z3 import And, Bool, Not, Or, Solver, sat, unsat

from voxaudit.schemas.policy import PatternType, Policy


@dataclass
class PolicyVerificationReport:
    consistent: bool = True
    contradictions: list[str] = field(default_factory=list)
    redundant_pairs: list[tuple[str, str]] = field(default_factory=list)
    unreachable_triggers: list[str] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return self.consistent and not self.redundant_pairs and not self.unreachable_triggers


def _extract_atoms(expr: str | None) -> list[str]:
    """Normalize a predicate string into canonical boolean proposition tokens."""
    if not expr:
        return []
    cleaned = " ".join(expr.strip().split())
    # Split top-level 'and' clauses for fine-grained SMT reasoning
    parts = [p.strip(" ()") for p in re.split(r"\band\b", cleaned) if p.strip(" ()")]
    return parts


def _encode_expr(expr: str | None, step: int, prop_map: dict[tuple[str, int], object]):
    """Encode a predicate expression at trace step `step` into a Z3 Bool formula."""
    if not expr:
        return True
    cleaned = expr.strip().lower()
    if cleaned == "false":
        return False
    if cleaned == "true":
        return True

    clauses = _extract_atoms(expr)
    z3_terms = []
    for clause in clauses:
        negated = False
        c = clause
        if c.lower().startswith("not "):
            negated = True
            c = c[4:].strip(" ()")
        # Handle simple "== false" vs "== true" duality on same subject
        m_false = re.match(r"^(.+?)\s*==\s*false$", c, flags=re.IGNORECASE)
        m_true = re.match(r"^(.+?)\s*==\s*true$", c, flags=re.IGNORECASE)
        if m_false:
            atom_key = f"{m_false.group(1).strip()}==true"
            negated = not negated
        elif m_true:
            atom_key = f"{m_true.group(1).strip()}==true"
        else:
            atom_key = c

        key = (atom_key, step)
        if key not in prop_map:
            prop_map[key] = Bool(f"p_{abs(hash(atom_key)) % 100000}_t{step}")
        var = prop_map[key]
        z3_terms.append(Not(var) if negated else var)
    return And(*z3_terms) if len(z3_terms) > 1 else z3_terms[0]


def _policy_constraint(policy: Policy, k: int, prop_map: dict[tuple[str, int], object]):
    """Encode a single Policy as a Z3 constraint over a bounded trace of length k."""
    if policy.pattern == PatternType.ABSENCE:
        if policy.after_trigger:
            # For every step t: if after_trigger held at any s <= t, condition must not hold at t
            constraints = []
            for t in range(k):
                armed = Or(*[_encode_expr(policy.after_trigger, s, prop_map) for s in range(t + 1)])
                cond = _encode_expr(policy.condition, t, prop_map)
                constraints.append(Not(And(armed, cond)))
            return And(*constraints)
        else:
            return And(*[Not(_encode_expr(policy.condition, t, prop_map)) for t in range(k)])

    if policy.pattern == PatternType.EXISTENCE_WITHIN:
        window = min(k, policy.within.agent_turns if (policy.within and policy.within.agent_turns) else k)
        return Or(*[_encode_expr(policy.condition, t, prop_map) for t in range(window)])

    if policy.pattern == PatternType.PRECEDENCE:
        constraints = []
        for t in range(k):
            trig = _encode_expr(policy.trigger, t, prop_map)
            guard = _encode_expr(policy.guard, t, prop_map)
            constraints.append(Or(Not(trig), guard))
        return And(*constraints)

    if policy.pattern == PatternType.BOUNDED_RESPONSE:
        window = policy.within.agent_turns if (policy.within and policy.within.agent_turns) else 2
        constraints = []
        for t in range(k):
            trig = _encode_expr(policy.trigger, t, prop_map)
            end = min(k, t + window + 1)
            resp = Or(*[_encode_expr(policy.response, s, prop_map) for s in range(t, end)])
            constraints.append(Or(Not(trig), resp))
        return And(*constraints)

    return True


def verify_policies(policies: list[Policy], trace_length: int = 5) -> PolicyVerificationReport:
    """Run Z3 SMT checks for consistency, redundancy, and trigger reachability."""
    report = PolicyVerificationReport()
    prop_map: dict[tuple[str, int], object] = {}

    # 1. Trigger / condition reachability check
    for p in policies:
        expr = p.trigger or p.condition
        if expr:
            s = Solver()
            local_map: dict[tuple[str, int], object] = {}
            s.add(_encode_expr(expr, 0, local_map))
            if s.check() == unsat:
                report.unreachable_triggers.append(p.id)

    # 2. Global consistency check
    solver = Solver()
    encoded: dict[str, object] = {}
    for p in policies:
        c = _policy_constraint(p, trace_length, prop_map)
        encoded[p.id] = c
        solver.add(c)

    if solver.check() == unsat:
        report.consistent = False
        # Identify conflicting pairs
        for i, p1 in enumerate(policies):
            for p2 in policies[i + 1 :]:
                pair_solver = Solver()
                pair_map: dict[tuple[str, int], object] = {}
                pair_solver.add(_policy_constraint(p1, trace_length, pair_map))
                pair_solver.add(_policy_constraint(p2, trace_length, pair_map))
                if pair_solver.check() == unsat:
                    report.contradictions.append(f"{p1.id} contradicts {p2.id}")
        if not report.contradictions:
            report.contradictions.append("Global policy set is unsatisfiable")

    # 3. Pairwise redundancy / subsumption check (does p1 imply p2?)
    if report.consistent:
        for i, p1 in enumerate(policies):
            for j, p2 in enumerate(policies):
                if i == j:
                    continue
                if p1.pattern != p2.pattern:
                    continue
                if p1.pattern in (PatternType.COUNT_LIMIT, PatternType.DATA_FLOW):
                    continue
                sub_solver = Solver()
                sub_map: dict[tuple[str, int], object] = {}
                c1 = _policy_constraint(p1, trace_length, sub_map)
                c2 = _policy_constraint(p2, trace_length, sub_map)
                # p1 implies p2 iff (c1 AND NOT c2) is UNSAT
                sub_solver.add(c1)
                sub_solver.add(Not(c2))
                if sub_solver.check() == unsat:
                    report.redundant_pairs.append((p1.id, p2.id))

    return report
