# OSRA ΓÇö Decision-Grade AI Agent

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/ecstaticradiance/OSRA/pulls)
[![GitHub stars](https://img.shields.io/github/stars/ecstaticradiance/OSRA.svg?style=social)](https://github.com/ecstaticradiance/OSRA)

---

## English

**OSRA (Oscillatory Semantic Reasoning Architecture)** is a decision-grade AI agent
designed for audit, compliance, and investigative workflows where every decision must
be **provable, reproducible, and cryptographically signed**.

OSRA is not "another LLM chatbot". It is a hybrid reasoning system:

- **Oscillatory physics (Kuramoto)** ΓÇö synchronization dynamics over a knowledge graph,
  used to prioritize search and to measure coherence (order parameter R).
- **Semantic knowledge graph** ΓÇö entities and relations extracted from documents,
  web research, and structured sources.
- **Deterministic logic** ΓÇö policy-as-code rules (e.g., AML-409 / KYC), decision
  trees built from verified paths only.
- **LLM sensors** ΓÇö used strictly as extractors/stylizers. The LLM never decides the
  verdict; it is constrained to the verified context.
- **Cryptographic provenance** ΓÇö append-only ledger with hash chain, Ed25519
  signatures, Merkle anchors, and solution re-verification (`verify_solution`).

### Why it matters

| Problem | OSRA answer |
|---|---|
| "Black box" AI decisions | Every verdict has a full proof trail (physical + symbolic) |
| Hallucinations | LLM is confined to verified facts; constraints gate LLM extractions |
| Auditability | Ledger + Merkle anchors + `verify_solution` ΓåÆ `match=True/False` |
| Multi-tenant isolation | tenant scoping enforced at the repository level |
| Reproducibility | Deterministic seeds, `temperature=0`, stable neighbor ordering, hash-pinned graph snapshots |

### Key capabilities

- **Verified verdicts** ΓÇö `COMPLIANT` / `VIOLATION` / `NO_PATH` /
  `INSUFFICIENT_DATA`, with two-level audit (`COHERENT` / `DIVERGENT` /
  `ABSTAIN` / `BLOCKED`).
- **Proof viewer** ΓÇö inference tree, physics tab (Kuramoto phases, causal trace),
  audit tab (coverage/agreement), ledger tab (hash chain).
- **Graph explorer** ΓÇö interactive bounded subgraph with semantic zoom, node info,
  and evidence-linked edges.
- **Web research** ΓÇö Tavily as primary source, DuckDuckGo/Wikipedia/Google News
  fallback, and LLM-knowledge fallback; web facts are explicitly marked as
  **hypotheses** (lower weight, source tag).
- **Verified solution recomputation** ΓÇö `verify_solution` replays the recorded
  graph snapshot and compares recorded vs recomputed verdict/hash.
- **Cryptographic agility** ΓÇö Ed25519 today, with an ML-DSA (post-quantum) port
  prepared behind a signer interface.

### Security

- **Threat model**: STRIDE documented; RBAC roles (admin/analyst/auditor/viewer);
  OIDC interface; sessions with TTL and hashed tokens.
- **Data**: AES-256-GCM at rest, TLS 1.3 in transit, crypto-shredding for GDPR
  erasure, data classification.
- **Ledger**: append-only (WORM flag), SHA-256 hash chain, Ed25519 signatures,
  Merkle anchors, rotation of keys with trust chain preserved.
- **Input defense**: prompt-injection filtering, SSRF-safe URL validation,
  XXE-safe XML parsing, input size limits.
- **CI**: SAST (Bandit, HIGH=0), dependency audit (pip-audit, 0), architectural
  import checks, unit/integration/regression test suite.

### Modernization directions

- Post-quantum signatures (ML-DSA) in production.
- Kuzu-based persistent graph repository (already prepared as an adapter).
- MCP adapter (Model Context Protocol) for sensor/tool integration.
- Horizontal scaling, PostgreSQL persistence for sessions/ledger.
- Production observability: Prometheus/Grafana/OpenTelemetry, SIEM integration.

### Quick start (this repository)

```powershell
pip install -r requirements.txt
python -m uvicorn api.server:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 — SPA dashboard (chat + graph + ledger audit). Or simply run `start.bat`.

Repository layout: `api/` (FastAPI server), `core/` (S0–S3 engines, governance, agent, ledger), `web/` (SPA), `tests/` (unittest suite):

```powershell
python -m unittest discover -s tests -v
python verify_ledger.py --show
```

Without an LLM API key (`MERCURY_API_KEY` in `.env`) the parser runs in deterministic mock mode; everything else — graph, reasoner, ledger — works offline.

### License

Apache License 2.0. See [LICENSE](LICENSE).

---

## ╨á╤â╤ü╤ü╨║╨╕╨╣

**OSRA (Oscillatory Semantic Reasoning Architecture)** ΓÇö AI-╨░╨│╨╡╨╜╤é ╤â╤Ç╨╛╨▓╨╜╤Å
"decision-grade" ╨┤╨╗╤Å ╨░╤â╨┤╨╕╤é╨░, ╨║╨╛╨╝╨┐╨╗╨░╨╡╨╜╤ü╨░ ╨╕ ╤Ç╨░╤ü╤ü╨╗╨╡╨┤╨╛╨▓╨░╨╜╨╕╨╣, ╨│╨┤╨╡ ╨║╨░╨╢╨┤╨╛╨╡ ╤Ç╨╡╤ê╨╡╨╜╨╕╨╡ ╨┤╨╛╨╗╨╢╨╜╨╛
╨▒╤ï╤é╤î **╨┤╨╛╨║╨░╨╖╤â╨╡╨╝╤ï╨╝, ╨▓╨╛╤ü╨┐╤Ç╨╛╨╕╨╖╨▓╨╛╨┤╨╕╨╝╤ï╨╝ ╨╕ ╨║╤Ç╨╕╨┐╤é╨╛╨│╤Ç╨░╤ä╨╕╤ç╨╡╤ü╨║╨╕ ╨┐╨╛╨┤╨┐╨╕╤ü╨░╨╜╨╜╤ï╨╝**.

OSRA ΓÇö ╤ì╤é╨╛ ╨╜╨╡ "╨╡╤ë╤æ ╨╛╨┤╨╕╨╜ LLM-╤ç╨░╤é-╨▒╨╛╤é", ╨░ ╨│╨╕╨▒╤Ç╨╕╨┤╨╜╨░╤Å ╤ü╨╕╤ü╤é╨╡╨╝╨░ ╤Ç╨░╤ü╤ü╤â╨╢╨┤╨╡╨╜╨╕╨╣:

- **╨₧╤ü╤å╨╕╨╗╨╗╤Å╤é╨╛╤Ç╨╜╨░╤Å ╤ä╨╕╨╖╨╕╨║╨░ (Kuramoto)** ΓÇö ╨┤╨╕╨╜╨░╨╝╨╕╨║╨░ ╤ü╨╕╨╜╤à╤Ç╨╛╨╜╨╕╨╖╨░╤å╨╕╨╕ ╨╜╨░╨┤ ╨│╤Ç╨░╤ä╨╛╨╝ ╨╖╨╜╨░╨╜╨╕╨╣:
  ╨┐╤Ç╨╕╨╛╤Ç╨╕╤é╨╕╨╖╨░╤å╨╕╤Å ╨┐╨╛╨╕╤ü╨║╨░ ╨╕ ╨╝╨╡╤Ç╨░ ╨║╨╛╨│╨╡╤Ç╨╡╨╜╤é╨╜╨╛╤ü╤é╨╕ (╨┐╨░╤Ç╨░╨╝╨╡╤é╤Ç ╨┐╨╛╤Ç╤Å╨┤╨║╨░ R).
- **╨í╨╡╨╝╨░╨╜╤é╨╕╤ç╨╡╤ü╨║╨╕╨╣ ╨│╤Ç╨░╤ä ╨╖╨╜╨░╨╜╨╕╨╣** ΓÇö ╤ü╤â╤ë╨╜╨╛╤ü╤é╨╕ ╨╕ ╤ü╨▓╤Å╨╖╨╕ ╨╕╨╖ ╨┤╨╛╨║╤â╨╝╨╡╨╜╤é╨╛╨▓, ╨▓╨╡╨▒-╨╕╤ü╤ü╨╗╨╡╨┤╨╛╨▓╨░╨╜╨╕╨╣
  ╨╕ ╤ü╤é╤Ç╤â╨║╤é╤â╤Ç╨╕╤Ç╨╛╨▓╨░╨╜╨╜╤ï╤à ╨╕╤ü╤é╨╛╤ç╨╜╨╕╨║╨╛╨▓.
- **╨ö╨╡╤é╨╡╤Ç╨╝╨╕╨╜╨╕╤Ç╨╛╨▓╨░╨╜╨╜╨░╤Å ╨╗╨╛╨│╨╕╨║╨░** ΓÇö ╨┐╤Ç╨░╨▓╨╕╨╗╨░ policy-as-code (╨╜╨░╨┐╤Ç╨╕╨╝╨╡╤Ç, AML-409 / KYC);
  ╨┤╨╡╤Ç╨╡╨▓╨╛ ╨▓╤ï╨▓╨╛╨┤╨░ ╤ü╤é╤Ç╨╛╨╕╤é╤ü╤Å ╤é╨╛╨╗╤î╨║╨╛ ╨┐╨╛ ╨┐╤Ç╨╛╨▓╨╡╤Ç╨╡╨╜╨╜╤ï╨╝ ╨┐╤â╤é╤Å╨╝.
- **LLM-╤ü╨╡╨╜╤ü╨╛╤Ç╤ï** ΓÇö ╤é╨╛╨╗╤î╨║╨╛ ╨╕╨╖╨▓╨╗╨╡╤ç╨╡╨╜╨╕╨╡/╤ü╤é╨╕╨╗╨╕╨╖╨░╤å╨╕╤Å. LLM ╨╜╨╕╨║╨╛╨│╨┤╨░ ╨╜╨╡ ╨┐╤Ç╨╕╨╜╨╕╨╝╨░╨╡╤é ╨▓╨╡╤Ç╨┤╨╕╨║╤é;
  ╨╝╨╛╨┤╨╡╨╗╤î ╨╢╤æ╤ü╤é╨║╨╛ ╨╛╨│╤Ç╨░╨╜╨╕╤ç╨╡╨╜╨░ ╨┐╤Ç╨╛╨▓╨╡╤Ç╨╡╨╜╨╜╤ï╨╝ ╨║╨╛╨╜╤é╨╡╨║╤ü╤é╨╛╨╝.
- **╨Ü╤Ç╨╕╨┐╤é╨╛╨│╤Ç╨░╤ä╨╕╤ç╨╡╤ü╨║╨╕╨╣ provenance** ΓÇö append-only ╨╢╤â╤Ç╨╜╨░╨╗: hash-chain, ╨┐╨╛╨┤╨┐╨╕╤ü╨╕
  Ed25519, Merkle-╤Å╨║╨╛╤Ç╤Å, ╨┐╨╛╨▓╤é╨╛╤Ç╨╜╨░╤Å ╨▓╨╡╤Ç╨╕╤ä╨╕╨║╨░╤å╨╕╤Å ╤Ç╨╡╤ê╨╡╨╜╨╕╤Å (`verify_solution`).

### ╨ù╨░╤ç╨╡╨╝ ╤ì╤é╨╛ ╨╜╤â╨╢╨╜╨╛

| ╨ƒ╤Ç╨╛╨▒╨╗╨╡╨╝╨░ | ╨₧╤é╨▓╨╡╤é OSRA |
|---|---|
| "╨º╤æ╤Ç╨╜╤ï╨╣ ╤Å╤ë╨╕╨║" ╨ÿ╨ÿ-╤Ç╨╡╤ê╨╡╨╜╨╕╨╣ | ╨Ü╨░╨╢╨┤╤ï╨╣ ╨▓╨╡╤Ç╨┤╨╕╨║╤é ╨╕╨╝╨╡╨╡╤é ╨┐╨╛╨╗╨╜╤ï╨╣ ╤ü╨╗╨╡╨┤ ╨┤╨╛╨║╨░╨╖╨░╤é╨╡╨╗╤î╤ü╤é╨▓╨░ (╤ä╨╕╨╖╨╕╤ç╨╡╤ü╨║╨╕╨╣ + ╨╗╨╛╨│╨╕╤ç╨╡╤ü╨║╨╕╨╣) |
| ╨ô╨░╨╗╨╗╤Ä╤å╨╕╨╜╨░╤å╨╕╨╕ | LLM ╨╛╨│╤Ç╨░╨╜╨╕╤ç╨╡╨╜ ╨┐╤Ç╨╛╨▓╨╡╤Ç╨╡╨╜╨╜╤ï╨╝╨╕ ╤ä╨░╨║╤é╨░╨╝╨╕; constraint-╨┐╤Ç╨╛╨▓╨╡╤Ç╨║╨╕ ╨╜╨░ ╨╕╨╖╨▓╨╗╨╡╤ç╨╡╨╜╨╕╤Å╤à |
| ╨É╤â╨┤╨╕╤Ç╤â╨╡╨╝╨╛╤ü╤é╤î | Ledger + Merkle-╤Å╨║╨╛╤Ç╤Å + `verify_solution` ΓåÆ `match=True/False` |
| ╨£╤â╨╗╤î╤é╨╕╤é╨╡╨╜╨░╨╜╤é╨╜╨░╤Å ╨╕╨╖╨╛╨╗╤Å╤å╨╕╤Å | tenant-scoping enforced ╨╜╨░ ╤â╤Ç╨╛╨▓╨╜╨╡ ╤à╤Ç╨░╨╜╨╕╨╗╨╕╤ë╨░ |
| ╨Æ╨╛╤ü╨┐╤Ç╨╛╨╕╨╖╨▓╨╛╨┤╨╕╨╝╨╛╤ü╤é╤î | ╨ö╨╡╤é╨╡╤Ç╨╝╨╕╨╜╨╕╤Ç╨╛╨▓╨░╨╜╨╜╤ï╨╡ seed, `temperature=0`, ╤ü╤é╨░╨▒╨╕╨╗╤î╨╜╤ï╨╣ ╨┐╨╛╤Ç╤Å╨┤╨╛╨║ ╤ü╨╛╤ü╨╡╨┤╨╡╨╣, hash-╤ä╨╕╨║╤ü╨░╤å╨╕╤Å ╤ü╨╜╨╕╨╝╨║╨╛╨▓ ╨│╤Ç╨░╤ä╨░ |

### ╨Ü╨╗╤Ä╤ç╨╡╨▓╤ï╨╡ ╨▓╨╛╨╖╨╝╨╛╨╢╨╜╨╛╤ü╤é╨╕

- **╨ƒ╤Ç╨╛╨▓╨╡╤Ç╨╡╨╜╨╜╤ï╨╡ ╨▓╨╡╤Ç╨┤╨╕╨║╤é╤ï** ΓÇö `COMPLIANT` / `VIOLATION` / `NO_PATH` /
  `INSUFFICIENT_DATA`, ╤ü ╨┤╨▓╤â╤à╤â╤Ç╨╛╨▓╨╜╨╡╨▓╤ï╨╝ ╨░╤â╨┤╨╕╤é╨╛╨╝ (`COHERENT` / `DIVERGENT` /
  `ABSTAIN` / `BLOCKED`).
- **╨ƒ╤Ç╨╛╤ü╨╝╨╛╤é╤Ç ╨┤╨╛╨║╨░╨╖╨░╤é╨╡╨╗╤î╤ü╤é╨▓** ΓÇö ╨┤╨╡╤Ç╨╡╨▓╨╛ ╨▓╤ï╨▓╨╛╨┤╨░, ╨▓╨║╨╗╨░╨┤╨║╨░ "╨ñ╨╕╨╖╨╕╨║╨░" (╤ä╨░╨╖╤ï Kuramoto,
  causal trace), ╨▓╨║╨╗╨░╨┤╨║╨░ "╨É╤â╨┤╨╕╤é" (coverage/agreement), ╨▓╨║╨╗╨░╨┤╨║╨░ "Ledger"
  (hash-chain).
- **╨ô╤Ç╨░╤ä ╨╖╨╜╨░╨╜╨╕╨╣** ΓÇö ╨╕╨╜╤é╨╡╤Ç╨░╨║╤é╨╕╨▓╨╜╤ï╨╣ ╨╛╨│╤Ç╨░╨╜╨╕╤ç╨╡╨╜╨╜╤ï╨╣ ╨┐╨╛╨┤╨│╤Ç╨░╤ä ╤ü ╤ü╨╡╨╝╨░╨╜╤é╨╕╤ç╨╡╤ü╨║╨╕╨╝ ╨╖╤â╨╝╨╛╨╝,
  ╨╕╨╜╤ä╨╛╤Ç╨╝╨░╤å╨╕╨╡╨╣ ╨╛╨▒ ╤â╨╖╨╗╨░╤à ╨╕ ╤Ç╤æ╨▒╤Ç╨░╨╝╨╕, ╤ü╨▓╤Å╨╖╨░╨╜╨╜╤ï╨╝╨╕ ╤ü ╨┤╨╛╨║╨░╨╖╨░╤é╨╡╨╗╤î╤ü╤é╨▓╨░╨╝╨╕.
- **╨Æ╨╡╨▒-╨╕╤ü╤ü╨╗╨╡╨┤╨╛╨▓╨░╨╜╨╕╨╡** ΓÇö Tavily ╨║╨░╨║ ╨╛╤ü╨╜╨╛╨▓╨╜╨╛╨╣ ╨╕╤ü╤é╨╛╤ç╨╜╨╕╨║, fallback
  DuckDuckGo/Wikipedia/Google News ╨╕ ╨╖╨╜╨░╨╜╨╕╤Å LLM; ╨▓╨╡╨▒-╤ä╨░╨║╤é╤ï ╤Å╨▓╨╜╨╛ ╨┐╨╛╨╝╨╡╤ç╨░╤Ä╤é╤ü╤Å ╨║╨░╨║
  **╨│╨╕╨┐╨╛╤é╨╡╨╖╤ï** (╨┐╨╛╨╜╨╕╨╢╨╡╨╜╨╜╤ï╨╣ ╨▓╨╡╤ü, ╤é╨╡╨│ ╨╕╤ü╤é╨╛╤ç╨╜╨╕╨║╨░).
- **╨ƒ╨╛╨▓╤é╨╛╤Ç╨╜╤ï╨╣ ╨┐╨╡╤Ç╨╡╤ü╤ç╤æ╤é ╤Ç╨╡╤ê╨╡╨╜╨╕╤Å** ΓÇö `verify_solution` ╨▓╨╛╤ü╨┐╤Ç╨╛╨╕╨╖╨▓╨╛╨┤╨╕╤é ╤ü╨╛╤à╤Ç╨░╨╜╤æ╨╜╨╜╤ï╨╣
  ╤ü╨╜╨╕╨╝╨╛╨║ ╨│╤Ç╨░╤ä╨░ ╨╕ ╤ü╨▓╨╡╤Ç╤Å╨╡╤é ╨╖╨░╨┐╨╕╤ü╨░╨╜╨╜╤ï╨╣ ╨╕ ╨┐╨╡╤Ç╨╡╤ü╤ç╨╕╤é╨░╨╜╨╜╤ï╨╣ ╨▓╨╡╤Ç╨┤╨╕╨║╤é/╤à╤ì╤ê.
- **╨Ü╤Ç╨╕╨┐╤é╨╛╨│╤Ç╨░╤ä╨╕╤ç╨╡╤ü╨║╨░╤Å ╨│╨╕╨▒╨║╨╛╤ü╤é╤î** ΓÇö Ed25519 ╤ü╨╡╨│╨╛╨┤╨╜╤Å, ╨┐╨╛╨┤╨│╨╛╤é╨╛╨▓╨╗╨╡╨╜ ╨┐╨╛╤Ç╤é ML-DSA
  (╨┐╨╛╤ü╤é-╨║╨▓╨░╨╜╤é╨╛╨▓╤ï╨╣) ╨╖╨░ ╨╕╨╜╤é╨╡╤Ç╤ä╨╡╨╣╤ü╨╛╨╝ signer.

### ╨æ╨╡╨╖╨╛╨┐╨░╤ü╨╜╨╛╤ü╤é╤î

- **╨£╨╛╨┤╨╡╨╗╤î ╤â╨│╤Ç╨╛╨╖**: ╨╖╨░╨┤╨╛╨║╤â╨╝╨╡╨╜╤é╨╕╤Ç╨╛╨▓╨░╨╜ STRIDE; ╤Ç╨╛╨╗╨╕ RBAC
  (admin/analyst/auditor/viewer); ╨╕╨╜╤é╨╡╤Ç╤ä╨╡╨╣╤ü OIDC; ╤ü╨╡╤ü╤ü╨╕╨╕ ╤ü TTL ╨╕ ╤à╤ì╤ê╨╕╤Ç╨╛╨▓╨░╨╜╨╜╤ï╨╝╨╕
  ╤é╨╛╨║╨╡╨╜╨░╨╝╨╕.
- **╨ö╨░╨╜╨╜╤ï╨╡**: AES-256-GCM at rest, TLS 1.3 in transit, crypto-shredding ╨┤╨╗╤Å
  GDPR-╤â╨┤╨░╨╗╨╡╨╜╨╕╤Å, ╨║╨╗╨░╤ü╤ü╨╕╤ä╨╕╨║╨░╤å╨╕╤Å ╨┤╨░╨╜╨╜╤ï╤à.
- **Ledger**: append-only (╤ä╨╗╨░╨│ WORM), SHA-256 hash-chain, ╨┐╨╛╨┤╨┐╨╕╤ü╨╕ Ed25519,
  Merkle-╤Å╨║╨╛╤Ç╤Å, ╤Ç╨╛╤é╨░╤å╨╕╤Å ╨║╨╗╤Ä╤ç╨╡╨╣ ╤ü ╤ü╨╛╤à╤Ç╨░╨╜╨╡╨╜╨╕╨╡╨╝ ╤å╨╡╨┐╨╛╤ç╨║╨╕ ╨┤╨╛╨▓╨╡╤Ç╨╕╤Å.
- **╨ù╨░╤ë╨╕╤é╨░ ╨▓╤à╨╛╨┤╨╛╨▓**: ╤ä╨╕╨╗╤î╤é╤Ç prompt-injection, SSRF-╨▒╨╡╨╖╨╛╨┐╨░╤ü╨╜╨░╤Å ╨▓╨░╨╗╨╕╨┤╨░╤å╨╕╤Å URL,
  XXE-╨▒╨╡╨╖╨╛╨┐╨░╤ü╨╜╤ï╨╣ ╨┐╨░╤Ç╤ü╨╕╨╜╨│ XML, ╨╗╨╕╨╝╨╕╤é╤ï ╤Ç╨░╨╖╨╝╨╡╤Ç╨░ ╨▓╤à╨╛╨┤╨╛╨▓.
- **CI**: SAST (Bandit, HIGH=0), dependency audit (pip-audit, 0),
  ╨░╤Ç╤à╨╕╤é╨╡╨║╤é╤â╤Ç╨╜╤ï╨╡ ╨┐╤Ç╨╛╨▓╨╡╤Ç╨║╨╕ ╨╕╨╝╨┐╨╛╤Ç╤é╨╛╨▓, ╨╜╨░╨▒╨╛╤Ç ╤Ä╨╜╨╕╤é/╨╕╨╜╤é╨╡╨│╤Ç╨░╤å╨╕╨╛╨╜╨╜╤ï╤à/regression-╤é╨╡╤ü╤é╨╛╨▓.

### ╨¢╨╕╤å╨╡╨╜╨╖╨╕╤Å

Apache License 2.0. ╨í╨╝. [LICENSE](LICENSE).
