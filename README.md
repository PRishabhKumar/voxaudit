# VoxAudit

Continuous safety auditing and invariant verification for voice-agent conversations.

VoxAudit turns conversation policies into executable checks. It evaluates call events with deterministic monitors, enriches events with semantic safety signals, stores verdicts for review, and provides testing tools for measuring detection quality.

## What it provides

- **Policy-as-code monitoring** using versioned YAML invariants.
- **Stateful trace auditing** with violation witnesses and event indexes.
- **Semantic enrichment** for PII, intent, toxicity, and prompt-injection signals.
- **SMT-based policy verification** with Z3 for contradictions, redundancy, and unreachable triggers.
- **Mutation testing** that injects known violations into clean traces and reports recall and false-positive rates.
- **FastAPI ingestion and review API** with SQLite storage by default.
- **Prometheus metrics** plus Docker Compose services for production-style development.
- **Optional local LLM judging** through Ollama for nuanced checks.

## Architecture

```text
Call events / traces
        │
        ▼
Semantic enrichment ──► PII, intent, toxicity, injection signals
        │
        ▼
Policy monitors ──────► deterministic invariant verdicts + witnesses
        │
        ├──────────────► SQLite / PostgreSQL / ClickHouse integrations
        ├──────────────► FastAPI review and ingestion endpoints
        └──────────────► Prometheus metrics and reviewer workflows

Policy YAML ──────────► loader ─► predicate parser ─► stateful automata
                         │
                         └──────► Z3 policy verification
```

## Repository layout

| Directory | Purpose |
| --- | --- |
| [`policies/`](policies/) | Versioned YAML safety invariants (`INV-01` through `INV-12`) |
| [`src/voxaudit/schemas/`](src/voxaudit/schemas/) | Pydantic event, policy, and verdict models |
| [`src/voxaudit/monitors/`](src/voxaudit/monitors/) | Policy loading, predicate parsing, automata, and trace monitoring |
| [`src/voxaudit/semantic/`](src/voxaudit/semantic/) | PII, intent, toxicity, and prompt-injection detection |
| [`src/voxaudit/verifier/`](src/voxaudit/verifier/) | Z3-based policy consistency verification |
| [`src/voxaudit/api/`](src/voxaudit/api/) | FastAPI application and persistence layer |
| [`src/voxaudit/judge/`](src/voxaudit/judge/) | Optional local LLM judge and scheduling |
| [`src/voxaudit/inject/`](src/voxaudit/inject/) | Violation mutation and recall benchmarking |
| [`src/voxaudit/sim/`](src/voxaudit/sim/) | Synthetic traces, adversarial simulation, and load testing |
| [`deploy/`](deploy/) | Docker Compose, database initialization, dashboards, and alert rules |
| [`tests/`](tests/) | Unit, API, property-based, semantic, and verifier tests |

## Requirements

- Python **3.11 or newer**
- `pip`
- Docker and Docker Compose for the optional full stack
- Ollama for the optional local LLM judge

The core package runs locally with SQLite. Optional integrations such as NATS, Valkey, PostgreSQL, ClickHouse, Streamlit, and ML models are listed in [`requirements-optional.txt`](requirements-optional.txt).

## Installation

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -e . -r requirements.txt
```

Copy the example configuration when you need custom local settings:

```bash
cp .env.example .env                 # macOS / Linux
Copy-Item .env.example .env           # Windows PowerShell
```

`.env` is intentionally ignored by Git. Never commit credentials or local service configuration.

## CLI usage

The package exposes the `voxaudit` command after installation. The same commands can be run with `python -m voxaudit.cli`.

```bash
# Verify all policy definitions with Z3
voxaudit verify-policies

# Audit one JSON trace against the policies
voxaudit check-trace data/samples/violating_call_sample.json

# Replay every JSON trace in a directory
voxaudit replay data/samples

# Generate synthetic clean traces
voxaudit generate-traces --count 5 --out-dir data/generated

# Measure recall by injecting violations into generated calls
voxaudit inject-benchmark --calls 50

# Run the end-to-end demonstration
voxaudit demo
```

Equivalent Make targets are available:

```bash
make test       # Run the test suite
make lint       # Run Ruff
make verify     # Verify policies
make benchmark  # Run mutation-testing benchmark
make demo       # Run the end-to-end demo
```

## FastAPI service

Start the local API with:

```bash
make api
```

The service listens on `http://localhost:8000` and exposes interactive documentation at `/docs`.

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service status and active policy count |
| `GET` | `/policies` | Loaded policy definitions |
| `POST` | `/events` | Enrich and process one call event |
| `POST` | `/traces` | Enrich and audit a complete call trace |
| `GET` | `/violations` | List stored violations with optional filters |
| `GET` | `/calls/{call_id}` | Retrieve events and violations for a call |
| `POST` | `/reviews` | Label a violation as true or false positive |
| `GET` | `/metrics` | Prometheus metrics |

Example health check:

```bash
curl http://localhost:8000/health
```

## Configuration

Runtime settings are read from environment variables. The complete local template is in [`.env.example`](.env.example).

| Variable | Default | Purpose |
| --- | --- | --- |
| `VOXAUDIT_ENV` | `local` | Runtime environment label |
| `VOXAUDIT_POLICIES_DIR` | `./policies` | Policy directory |
| `VOXAUDIT_SQLITE_PATH` | `./data/voxaudit.db` | Local SQLite database path |
| `POSTGRES_DSN` | Local Docker value | PostgreSQL connection string |
| `CLICKHOUSE_HOST` / `CLICKHOUSE_PORT` | `localhost` / `8123` | ClickHouse connection settings |
| `NATS_URL` | `nats://localhost:4222` | NATS messaging endpoint |
| `VALKEY_URL` | `valkey://localhost:6379/0` | Valkey state/cache endpoint |
| `OLLAMA_HOST` | `http://localhost:11434` | Local Ollama endpoint |
| `OLLAMA_MODEL` | `qwen3:4b` | Local judge model |
| `JUDGE_DAILY_BUDGET` | `2000` | Maximum daily judge requests |

## Full local stack

Install optional dependencies when you need the reviewer console or external service integrations:

```bash
pip install -r requirements-optional.txt
make up
make console
```

The Compose configuration in [`deploy/docker-compose.yml`](deploy/docker-compose.yml) includes NATS, Valkey, PostgreSQL, ClickHouse, Prometheus, Alertmanager, and Grafana. Stop the stack with:

```bash
make down
```

## Testing and quality checks

Run the complete suite with:

```bash
pytest -q
```

Or use:

```bash
make test
make lint
```

The tests cover schemas, policy monitors, semantic checks, API behavior, property-based monitor behavior, mutation testing, and Z3 policy verification. On Windows, Z3 may require the installed `libz3.dll` to be permitted by local application-control policies.

## Development notes

- Source code uses the `src/` layout; editable installation or `PYTHONPATH=src` is required for local development.
- Policies are data files, so changes to [`policies/`](policies/) should be accompanied by tests or updated benchmark expectations.
- Local databases, caches, virtual environments, generated traces, and environment files should remain uncommitted.
- The project supports an offline/local workflow; external LLM access is not required for the deterministic monitoring path.

## License

VoxAudit is released under the Apache License 2.0. See [`pyproject.toml`](pyproject.toml) for package metadata and review the licenses of third-party dependencies before redistribution.
