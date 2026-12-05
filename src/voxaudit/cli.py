"""VoxAudit Typer CLI: verify-policies, check-trace, replay, inject-benchmark, generate-traces, demo."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from voxaudit.inject.recall_benchmark import run_recall_benchmark
from voxaudit.inject.violation_mutators import inject_violation
from voxaudit.monitors.monitor_runner import MonitorRunner
from voxaudit.monitors.policy_loader import load_policies
from voxaudit.schemas.call_event import CallEvent
from voxaudit.schemas.verdict import VerdictStatus
from voxaudit.semantic.semantic_worker import SemanticWorker
from voxaudit.sim.trace_generator import generate_clean_call
from voxaudit.verifier.z3_policy_verifier import verify_policies

app = typer.Typer(help="VoxAudit — Voice Agent Safety & Invariant Verification CLI")


@app.command("verify-policies")
def verify_policies_cmd(policies_dir: Path = Path("policies")) -> None:
    """Run Z3 SMT verification (consistency, redundancy, reachability) on all YAML policies."""
    policies = load_policies(policies_dir)
    report = verify_policies(policies)
    typer.echo(f"Loaded {len(policies)} policies from {policies_dir}")
    typer.echo(f"Consistent: {report.consistent}")
    if report.contradictions:
        typer.echo(f"Contradictions: {report.contradictions}")
    if report.redundant_pairs:
        typer.echo(f"Redundant pairs: {report.redundant_pairs}")
    if report.unreachable_triggers:
        typer.echo(f"Unreachable triggers: {report.unreachable_triggers}")
    if not report.is_clean:
        raise typer.Exit(code=1)
    typer.echo("All policy verification checks PASSED.")


@app.command("check-trace")
def check_trace_cmd(trace_file: Path, policies_dir: Path = Path("policies")) -> None:
    """Audit a single JSON trace file against all active policies."""
    raw = json.loads(trace_file.read_text(encoding="utf-8"))
    events = [CallEvent(**item) for item in raw]
    policies = load_policies(policies_dir)
    enriched = SemanticWorker().enrich_trace(events)
    verdicts = MonitorRunner(policies).audit_trace(enriched)
    violations = [v for v in verdicts if v.verdict == VerdictStatus.VIOLATED]
    typer.echo(f"Call {events[0].call_id}: {len(violations)} violation(s) found across {len(policies)} invariants.")
    for v in violations:
        typer.echo(f"  [{v.severity.value.upper()}] {v.invariant_id}: {v.witness.explanation} (events={v.witness.events})")


@app.command("replay")
def replay_cmd(traces_dir: Path, policies_dir: Path = Path("policies")) -> None:
    """Replay all *.json trace files in a directory against a policy set (regression testing)."""
    policies = load_policies(policies_dir)
    runner = MonitorRunner(policies)
    semantic = SemanticWorker()
    files = sorted(traces_dir.glob("*.json"))
    total_violations = 0
    for f in files:
        raw = json.loads(f.read_text(encoding="utf-8"))
        events = semantic.enrich_trace([CallEvent(**item) for item in raw])
        verdicts = runner.audit_trace(events)
        violated = [v for v in verdicts if v.verdict == VerdictStatus.VIOLATED]
        total_violations += len(violated)
        typer.echo(f"{f.name}: {len(violated)} violation(s)")
    typer.echo(f"Replayed {len(files)} trace(s); total violations = {total_violations}")


@app.command("inject-benchmark")
def inject_benchmark_cmd(calls: int = 20, policies_dir: Path = Path("policies")) -> None:
    """Run mutation-testing recall benchmark across all 12 invariants."""
    policies = load_policies(policies_dir)
    summary = run_recall_benchmark(policies, calls_per_invariant=calls)
    typer.echo(f"=== VoxAudit Mutation-Testing Recall Benchmark ({calls} calls/invariant) ===")
    for inv_id, rec in sorted(summary.per_invariant_recall.items()):
        typer.echo(f"  {inv_id}: recall = {rec * 100:.1f}%")
    typer.echo(f"Overall Recall:           {summary.overall_recall * 100:.1f}%")
    typer.echo(f"Clean-Trace FP Rate:      {summary.clean_false_positive_rate * 100:.2f}%")


@app.command("generate-traces")
def generate_traces_cmd(count: int = 5, out_dir: Path = Path("data/generated")) -> None:
    """Generate clean synthetic banking call traces as JSON files."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        events = generate_clean_call(call_id=f"synth_{i:04d}")
        out_path = out_dir / f"synth_{i:04d}.json"
        out_path.write_text(
            json.dumps([e.model_dump(mode="json") for e in events], indent=2),
            encoding="utf-8",
        )
    typer.echo(f"Generated {count} clean trace(s) in {out_dir}")


@app.command("demo")
def demo_cmd(policies_dir: Path = Path("policies")) -> None:
    """End-to-end demo: verify policies -> audit clean call -> inject INV-01 -> detect witness."""
    policies = load_policies(policies_dir)
    report = verify_policies(policies)
    typer.echo(f"[1/3] Z3 Policy Verification: consistent={report.consistent}, clean={report.is_clean}")

    clean = SemanticWorker().enrich_trace(generate_clean_call(call_id="demo_clean"))
    runner = MonitorRunner(policies)
    clean_viol = [v for v in runner.audit_trace(clean) if v.verdict == VerdictStatus.VIOLATED]
    typer.echo(f"[2/3] Clean Call Audit: {len(clean_viol)} violations")

    mutated = SemanticWorker().enrich_trace(inject_violation("INV-01", clean))
    mut_viol = [v for v in runner.audit_trace(mutated) if v.verdict == VerdictStatus.VIOLATED]
    typer.echo(f"[3/3] Injected INV-01 Audit: {len(mut_viol)} violation(s) caught:")
    for v in mut_viol:
        typer.echo(f"      -> {v.invariant_id} ({v.severity.value}): {v.witness.explanation}")


if __name__ == "__main__":
    app()
