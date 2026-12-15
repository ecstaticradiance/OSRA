# Advisor OSRA — Hybrid Wave-Semantic Reasoning Engine

> Decision-grade AI agent: question → task → (file / internet) → knowledge graph → deterministic semantic inference tree → auditable cryptographic trail.

Advisor OSRA is an end-to-end AI agent architecture that combines **nonlinear physics-inspired computation** (Kuramoto oscillators, Ricci flow) with **deterministic semantic reasoning** and an **immutable cryptographic ledger** of every decision step. It ships with a FastAPI backend, an ingestion pipeline, and a browser SPA dashboard.

## Highlights

- **S0 Continuum** — Kuramoto solver (RK4) for emergent state dynamics, homeostasis, Ricci-flow curvature.
- **S1 / S1.5 Language layer** — WALS-based linearization, entanglement morphisms.
- **S2 Cognition** — Spotlight WLC attention, Hub-ALU (STEM), TRIZ surgery, uncertainty quantification.
- **S3 Goal layer** — hyperbolic goal space, Goal Gate.
- **Governance as code** — policy-as-code, phase invalidation, audit trail.
- **Cryptographic ledger** — SHA-256 hash chain + Ed25519 signatures per entry, verifiable end-to-end.
- **Ingestion** — PDF / TXT / DOCX / CSV / JSON / URL → LLM-parsed knowledge graph triplets.
- **SPA dashboard** — chat agent, knowledge-graph view, ledger audit panel.

## Architecture

| Layer | Module | Role |
|---|---|---|
| S0 | `core/s0_continuum.py` | Kuramoto solver, homeostasis, Ricci flow |
| S1/S1.5 | `core/s1_wals.py` | WALS linearization, entanglement morphisms |
| S2 | `core/s2_cognition.py` | Spotlight WLC, Hub-ALU, TRIZ surgery |
| S3 | `core/s3_hyperphasor.py` | Hyperbolic space, Goal Gate |
| Governance | `core/governance.py` | Policy-as-Code, Phase Invalidation, audit |
| LLM | `core/llm.py` | OpenAI-compatible API (Mercury / OpenAI) |
| Ingestion | `core/parser.py`, `core/graph_store.py` | LLM parsing of text/files/URLs into triplets |
| Agent | `core/agent.py` | Intent Router, MathEngine, SemanticProbe, Composer |
| Audit | `core/ledger.py` | Hash chain + Ed25519 signatures |
| API | `api/server.py` | FastAPI: `/api/chat`, `/api/upload`, `/api/ledger/verify` |
| UI | `web/` | SPA dashboard (chat + graph + audit) |

## Quick start

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) set an LLM API key for live parsing
#    .env:  MERCURY_API_KEY=sk_...
#           MERCURY_BASE_URL=https://api.inceptionlabs.ai/v1
#           MERCURY_MODEL=mercury-3
#    Without a key, the parser falls back to a deterministic mock mode.

# 3. Run the server
python -m uvicorn api.server:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** → chat agent SPA.

## API

| Method | Route | Description |
|---|---|---|
| POST | `/api/chat` | `{message}` → answer + steps + provenance + ledger signature |
| POST | `/api/upload` | multipart file (PDF/TXT/DOCX/CSV/JSON) → `{task_id}` |
| POST | `/api/upload_url` | `{url}` → `{task_id}` |
| GET | `/api/ingest_status/{task_id}` | background ingestion status |
| GET | `/api/state` | knowledge graph |
| GET | `/api/ledger/verify` | integrity check of the whole ledger |
| GET | `/api/ledger` | all entries + public key |

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Ledger verification

```powershell
python verify_ledger.py
python verify_ledger.py --show
```

The ledger auto-generates an Ed25519 keypair in `keys/` on first run (gitignored) — no setup required.

## Screenshots

*(Add screenshots of the dashboard — chat tab, graph tab, ledger tab.)*

## Disclaimer

This repository is a portfolio-grade demonstration. It is not a financial, legal, or security product. All computations are illustrative.
