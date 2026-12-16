# OSRA — Decision-Grade AI Agent

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/ecstaticradiance/OSRA/pulls)
[![GitHub stars](https://img.shields.io/github/stars/ecstaticradiance/OSRA.svg?style=social)](https://github.com/ecstaticradiance/OSRA)

---

## English

**OSRA (Oscillatory Semantic Reasoning Architecture)** is a decision-grade AI agent
designed for audit, compliance, and investigative workflows where every decision must
be **provable, reproducible, and cryptographically signed**.

OSRA is not "another LLM chatbot". It is a hybrid reasoning system:

- **Oscillatory physics (Kuramoto)** — synchronization dynamics over a knowledge graph,
  used to prioritize search and to measure coherence (order parameter R).
- **Semantic knowledge graph** — entities and relations extracted from documents,
  web research, and structured sources.
- **Deterministic logic** — policy-as-code rules (e.g., AML-409 / KYC), decision
  trees built from verified paths only.
- **LLM sensors** — used strictly as extractors/stylizers. The LLM never decides the
  verdict; it is constrained to the verified context.
- **Cryptographic provenance** — append-only ledger with hash chain, Ed25519
  signatures, Merkle anchors, and solution re-verification (`verify_solution`).

### Role fit — which task this project solves

This repository is the **flagship AI Engineer portfolio piece**. It demonstrates:

- Production-grade LLM agent architecture (not a thin API wrapper): ingestion → knowledge graph → hybrid reasoning (Kuramoto physics + semantic tree) → verifiable output.
- Solving hard reliability tasks for AI decision systems: deterministic logic, policy-as-code, two-level audit, cryptographic ledger.
- Full-stack delivery: FastAPI backend + SPA dashboard + test suite.

### Why it matters

| Problem | OSRA answer |
|---|---|
| "Black box" AI decisions | Every verdict has a full proof trail (physical + symbolic) |
| Hallucinations | LLM is confined to verified facts; constraints gate LLM extractions |
| Auditability | Ledger + Merkle anchors + `verify_solution` → `match=True/False` |
| Multi-tenant isolation | tenant scoping enforced at the repository level |
| Reproducibility | Deterministic seeds, `temperature=0`, stable neighbor ordering, hash-pinned graph snapshots |

### Key capabilities

- **Verified verdicts** — `COMPLIANT` / `VIOLATION` / `NO_PATH` /
  `INSUFFICIENT_DATA`, with two-level audit (`COHERENT` / `DIVERGENT` /
  `ABSTAIN` / `BLOCKED`).
- **Proof viewer** — inference tree, physics tab (Kuramoto phases, causal trace),
  audit tab (coverage/agreement), ledger tab (hash chain).
- **Graph explorer** — interactive bounded subgraph with semantic zoom, node info,
  and evidence-linked edges.
- **Web research** — Tavily as primary source, DuckDuckGo/Wikipedia/Google News
  fallback, and LLM-knowledge fallback; web facts are explicitly marked as
  **hypotheses** (lower weight, source tag).
- **Verified solution recomputation** — `verify_solution` replays the recorded
  graph snapshot and compares recorded vs recomputed verdict/hash.
- **Cryptographic agility** — Ed25519 today, with an ML-DSA (post-quantum) port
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

## Русский

**OSRA (Oscillatory Semantic Reasoning Architecture)** — AI-агент уровня
"decision-grade" для аудита, комплаенса и расследований, где каждое решение должно
быть **доказуемым, воспроизводимым и криптографически подписанным**.

OSRA — это не "ещё один LLM-чат-бот", а гибридная система рассуждений:

- **Осцилляторная физика (Kuramoto)** — динамика синхронизации над графом знаний:
  приоритизация поиска и мера когерентности (параметр порядка R).
- **Семантический граф знаний** — сущности и связи из документов, веб-исследований
  и структурированных источников.
- **Детерминированная логика** — правила policy-as-code (например, AML-409 / KYC);
  дерево вывода строится только по проверенным путям.
- **LLM-сенсоры** — только извлечение/стилизация. LLM никогда не принимает вердикт;
  модель жёстко ограничена проверенным контекстом.
- **Криптографический provenance** — append-only журнал: hash-chain, подписи
  Ed25519, Merkle-якоря, повторная верификация решения (`verify_solution`).

### Зачем это нужно

| Проблема | Ответ OSRA |
|---|---|
| "Чёрный ящик" ИИ-решений | Каждый вердикт имеет полный след доказательства (физический + логический) |
| Галлюцинации | LLM ограничен проверенными фактами; constraint-проверки на извлечениях |
| Аудируемость | Ledger + Merkle-якоря + `verify_solution` → `match=True/False` |
| Мультитенантная изоляция | tenant-scoping enforced на уровне хранилища |
| Воспроизводимость | Детерминированные seed, `temperature=0`, стабильный порядок соседей, hash-фиксация снимков графа |

### Ключевые возможности

- **Проверенные вердикты** — `COMPLIANT` / `VIOLATION` / `NO_PATH` /
  `INSUFFICIENT_DATA`, с двухуровневым аудитом (`COHERENT` / `DIVERGENT` /
  `ABSTAIN` / `BLOCKED`).
- **Просмотр доказательств** — дерево вывода, вкладка "Физика" (фазы Kuramoto,
  causal trace), вкладка "Аудит" (coverage/agreement), вкладка "Ledger"
  (hash-chain).
- **Граф знаний** — интерактивный ограниченный подграф с семантическим зумом,
  информацией об узлах и рёбрами, связанными с доказательствами.
- **Веб-исследование** — Tavily как основной источник, fallback
  DuckDuckGo/Wikipedia/Google News и знания LLM; веб-факты явно помечаются как
  **гипотезы** (пониженный вес, тег источника).
- **Повторный пересчёт решения** — `verify_solution` воспроизводит сохранённый
  снимок графа и сверяет записанный и пересчитанный вердикт/хэш.
- **Криптографическая гибкость** — Ed25519 сегодня, подготовлен порт ML-DSA
  (пост-квантовый) за интерфейсом signer.

### Безопасность

- **Модель угроз**: задокументирован STRIDE; роли RBAC
  (admin/analyst/auditor/viewer); интерфейс OIDC; сессии с TTL и хэшированными
  токенами.
- **Данные**: AES-256-GCM at rest, TLS 1.3 in transit, crypto-shredding для
  GDPR-удаления, классификация данных.
- **Ledger**: append-only (флаг WORM), SHA-256 hash-chain, подписи Ed25519,
  Merkle-якоря, ротация ключей с сохранением цепочки доверия.
- **Защита входов**: фильтр prompt-injection, SSRF-безопасная валидация URL,
  XXE-безопасный парсинг XML, лимиты размера входов.
- **CI**: SAST (Bandit, HIGH=0), dependency audit (pip-audit, 0),
  архитектурные проверки импортов, набор юнит/интеграционных/regression-тестов.

### Лицензия

Apache License 2.0. См. [LICENSE](LICENSE).
