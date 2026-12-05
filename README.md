# VoxAudit — Continuous Voice-Agent Safety & Invariant Verification

**VoxAudit** is a 100% free and open-source continuous auditing framework for autonomous voice agents. It verifies 100% of calls against machine-checkable safety & compliance invariants (policy-as-code), enriches transcripts with semantic checks, budgets an offline/local LLM judge for nuanced rules, and proves its own detection quality via mutation testing.

---

## Architecture

- **Tier 1 (Deterministic Automata — 100% coverage, ≤ 5s):** Stateful finite-state machines compiled from YAML policies (`absence`, `precedence`, `bounded_response`, `existence_within`, `count_limit`, `data_flow`) with exact **witness** event indices.
- **Tier 2 (Semantic Checks — 100% coverage):** PII detection & masking, caller intent detection (`human_request`, `opt_out`, `distress`), agent toxicity, and prompt-injection detection.
- **Tier 3 (Local LLM Judge — Priority-queued & budgeted):** Local Ollama (`qwen3:4b` / `qwen3:8b`) with strict Pydantic JSON output, priority queue (critical → high → random sample), and offline heuristic fallback.
- **Offline Policy Verifier (Z3 SMT):** Checks the invariant set for contradictions, redundancy, and unreachable triggers before deployment.
- **Self-Testing Auditor (Violation Injector):** Mutates clean traces to inject known violations for all 12 invariants and measures recall & false-positive rate.
- **Observability & Review:** FastAPI ingest/aggregator API, Prometheus metrics, Grafana dashboard, Alertmanager rules, and a Streamlit Reviewer Console.

---

## Simple, Self-Documenting Folder Structure

```
voxaudit/
├── policies/                        # All 12 versioned YAML invariants (INV-01 .. INV-12)
├── src/voxaudit/
│   ├── schemas/                     # call_event.py, verdict.py, policy.py
│   ├── monitors/                    # predicate_parser.py, pattern_automata.py, policy_loader.py, monitor_runner.py, reference_oracle.py
│   ├── verifier/                    # z3_policy_verifier.py
│   ├── semantic/                    # pii_detector.py, intent_detector.py, toxicity_detector.py, injection_detector.py, semantic_worker.py
│   ├── judge/                       # judge_prompts.py, ollama_judge.py, judge_scheduler.py
│   ├── ingest/                      # event_bus.py, state_store.py
│   ├── api/                         # storage.py, fastapi_server.py
│   ├── inject/                      # violation_mutators.py, recall_benchmark.py
│   ├── sim/                         # trace_generator.py, adversarial_simulator.py, locust_load_test.py
│   ├── agent/                       # reference_agent.py
│   ├── stats/                       # statistical_auditor.py
│   └── cli.py                       # Typer CLI
├── console/                         # reviewer_console.py (Streamlit)
├── deploy/                          # docker-compose.yml, postgres_init.sql, clickhouse_init.sql, prometheus.yml, alert_rules.yml, grafana_dashboard.json
├── data/samples/                    # Sample clean & violating call traces
└── tests/                           # Unit, Hypothesis property-based, Z3, recall, and API tests
```

---

## Quick Start (Zero-Docker Local Mode)

```bash
# 1. Install core dependencies
pip install -e . -r requirements.txt

# 2. Run the full test suite (unit + Hypothesis property-based + Z3 + recall + API)
make test

# 3. Run the end-to-end CLI demo
make demo

# 4. Run Z3 policy verification & mutation-testing recall benchmark
make verify
make benchmark

# 5. Start the FastAPI server (http://localhost:8000/docs & /metrics)
make api
```

## Full Stack with Docker Compose & Reviewer Console

```bash
# Bring up NATS JetStream, Valkey, PostgreSQL, ClickHouse, Prometheus, Grafana, Alertmanager
make up

# Launch the Streamlit Reviewer Console (requires streamlit from requirements-optional.txt)
make console
```

## License

100% free & open-source stack (Apache-2.0 / MIT / BSD / PostgreSQL / AGPL-3.0 OSS). Zero paid APIs or credit-card-gated services.
