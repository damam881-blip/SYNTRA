# Network Simulator Backend

Backend for an AI-powered 3D networking learning and troubleshooting simulator.

## Technology Stack

- Python 3.12
- FastAPI
- PostgreSQL
- SQLAlchemy
- AI System with cloud-first runtime and local fallback
- Custom deterministic Network Simulation Engine

## Architecture

The backend follows a **Modular Monolith Architecture**, separating application modules, infrastructure, and the simulation engine.

### Application Structure

- `app/core/`: Shared configuration, exceptions, and common utilities.
- `app/db/`: PostgreSQL connection and persistence infrastructure.
- `app/modules/projects/`: Project management and lifecycle.
- `app/modules/topology/`: Network topology and device configuration management.
- `app/modules/simulation/`: Simulation orchestration, API handling, and snapshot preparation.
- `app/modules/ai/`: AI request routing, context building, model/provider integration, retrieval, and response validation.
- `app/modules/logs/`: Project and simulation logging.
- `app/engine/`: Pure Python deterministic network simulation engine.
- `tests/unit/`: Unit tests for individual components.
- `tests/integration/`: Integration tests between components.

## AI Direction

SYNTRA follows a **Cloud-primary runtime strategy with a Local AI fallback**, but paid Cloud deployment is activated only after the AI system and fallback have been validated.

- **Experimentation first:** Model selection, Evaluation, RAG, Embeddings, justified Fine-tuning/LoRA experiments, and Benchmarking must first be carried out on Kaggle and/or Google Colab. Do not use paid Cloud GPU resources for routine early experimentation.
- **Readiness gate:** The primary model/system must demonstrate stable and efficient performance on representative SYNTRA tasks, the self-hosted RAG/embedding pipeline must be validated, and the Local fallback must be implemented and successfully tested before Cloud deployment.
- **Primary runtime after approval:** A self-hosted Cloud model. RunPod Serverless with an NVIDIA L4 GPU (24 GB VRAM), scale-to-zero, and one worker is an initial economical deployment candidate, not a permanent provider/GPU decision.
- **Fallback runtime:** A suitable self-hosted Local model for essential AI assistance when Cloud inference is unavailable. It must be independently tested and is not expected to match the primary model's full capabilities.
- **No external AI APIs:** SYNTRA must not call third-party hosted AI APIs for answers, explanations, tutoring, troubleshooting, recommendations, embeddings, reranking, RAG, or any other AI response. The team builds and controls its own AI pipeline and inference service, using suitable open-weight models and open-source software as controlled building blocks.
- **Cloud cost control:** After the readiness gate, use usage-based Serverless billing. Flex workers scale to zero when idle, so GPU compute is not charged while workers are stopped. Compute charges apply while workers run, including cold starts, request processing, and configured idle timeout; storage may be billed separately. No fixed monthly compute amount is assumed.
- **Knowledge:** A SYNTRA-controlled Knowledge/RAG layer supported by an independent AI data pipeline covering knowledge, instructions, synthetic scenarios, and evaluation data.
- **Future ground truth:** Simulation-derived datasets generated and validated through the deterministic Simulation Engine.

The deterministic Simulation Engine remains the authoritative source of network behavior and simulation results. The AI may explain and interpret those results, but must not override or contradict them.

See [`docs/AI_DEVELOPMENT_DIRECTION.md`](docs/AI_DEVELOPMENT_DIRECTION.md) for the full strategic direction.

## Quality checks

- Windows: `.\\scripts\\check.ps1`
- Any OS (Linux/macOS/Windows): `python scripts/check.py`
- Or via venv: `.venv/bin/python scripts/check.py`

## Local database

PostgreSQL is the only supported database. `scripts/dev_db.py` starts an
embedded PostgreSQL instance (the `pgserver` package from the `testing` extra)
on `127.0.0.1:5432` and persists its data in `.pgdata/`, so no system-wide
install or Docker is needed:

- Windows: `.venv\\Scripts\\python.exe scripts\\dev_db.py --migrate`
- Linux/macOS: `.venv/bin/python scripts/dev_db.py --migrate`

`--migrate` applies the Alembic migrations. The port matches the default
`SYNTRA_DATABASE_URL`, so no environment variable is required; set that variable
to use an existing PostgreSQL server instead. Ctrl+C stops the server and keeps
the data directory.

For a GUI, install the VS Code [PostgreSQL extension](https://marketplace.visualstudio.com/items?itemName=ms-ossdata.vscode-pgsql).
`.vscode/settings.json` defines a "Syntra local (dev_db.py)" connection in the
"Local" server group, so the schema and data can be browsed from the PostgreSQL
view.

## Architectural Rules

1. The Simulation Engine is the authoritative source of network connectivity and Ping results.
2. `app/engine/` must remain independent of FastAPI, PostgreSQL, SQLAlchemy, and AI dependencies.
3. The AI System may explain simulation results but must not override or modify them.
4. The AI runtime is cloud-first with a local fallback. Model/provider abstraction must allow the cloud provider, GPU, or model to be replaced.
5. No specific commercial hosted AI API is a mandatory dependency without explicit project approval.
6. Domain models and persistence models must remain conceptually separate.
7. Unapproved network behavior, data contracts, and AI implementation details must not be treated as finalized requirements.

## Current Development Status

Milestone M0 - Development Foundation.

Current architecture and requirements are based on the latest approved Phase 1 Documentation baseline.

Detailed network validation, Ping and Static Routing behavior, API contracts, database schema, and AI model selection will be finalized as the related team outputs are reviewed and approved.
