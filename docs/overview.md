# OSRA — Architecture & Pipeline Overview

---

## English

### High-level architecture

OSRA is a modular monolith with a hexagonal architecture:

- **domain** — pure logic (Kuramoto physics, phase-locking, decision rules,
  ledger primitives) with no infrastructure imports.
- **application** — use cases (`run_reasoning`, `verify_solution`, sessions,
  enrichment) that accept ports via constructors.
- **ports** — structural protocols (`typing.Protocol`): `GraphRepository`,
  `LedgerPort`, `SensorPort`, `WebSearchPort`.
- **adapters** — implementations (in-memory graph, Kuzu graph, JSON ledger,
  sensor wrappers, Tavily/DDG search, MCP).
- **api** — thin FastAPI routes calling use cases only.
- **infrastructure** — config, logging, secrets, observability.

### Reasoning pipeline

```
User question
  → Intent/Scenario router (deterministic heuristics + LLM as tie-breaker)
  → Entity resolution (canonical graph nodes)
  → Working subgraph: BFS from seeds (depth/budget profile, drop_reasons)
  → Kuramoto field (vectorized RK4; deterministic phase init)
  → Path search within subgraph (phase-ordered DFS, bounded visits)
  → Rule application (policy-as-code: AML-409 / KYC)
  → Two-level audit (physical resonance vs symbolic proof; coverage/agreement)
  → Goal gate (blocking only when no proof exists)
  → Provenance package → signed ledger entry (Ed25519 + Merkle)
  → LLM composition of the answer from verified context only
```

### Decision-grade guarantees

- **Reproducibility**: fixed seeds, `temperature=0`, sorted neighbor expansion,
  graph snapshot hashes pinned in the ledger.
- **Verifiability**: `verify_solution` replays the recorded snapshot and
  recomputes the verdict; mismatch → `match=False`.
- **Honesty**: `ABSTAIN` when there is no proof; `DIVERGENT` when physics and
  logic disagree; web/LLM facts are labeled as hypotheses.

---

## Русский

### Архитектура верхнего уровня

OSRA — модульный монолит с гексагональной архитектурой:

- **domain** — чистая логика (физика Kuramoto, phase-locking, правила вывода,
  примитивы журнала) без импортов инфраструктуры.
- **application** — use cases (`run_reasoning`, `verify_solution`, сессии,
  обогащение), принимающие порты через конструктор.
- **ports** — структурные протоколы (`typing.Protocol`): `GraphRepository`,
  `LedgerPort`, `SensorPort`, `WebSearchPort`.
- **adapters** — реализации (граф в памяти, граф Kuzu, JSON-ledger, обёртки
  сенсоров, поиск Tavily/DDG, MCP).
- **api** — тонкие FastAPI-роуты, вызывающие только use cases.
- **infrastructure** — конфигурация, логирование, секреты, наблюдаемость.

### Пайплайн рассуждений

```
Вопрос пользователя
  → Роутер намерения/сценария (детерминированные эвристики + LLM как третейский судья)
  → Разрешение сущностей (канонические узлы графа)
  → Рабочий подграф: BFS от seed (профиль глубины/бюджета, drop_reasons)
  → Поле Kuramoto (векторизованный RK4; детерминированная инициализация фаз)
  → Поиск путей в подграфе (DFS с упорядочиванием по фазам, ограниченные обходы)
  → Применение правил (policy-as-code: AML-409 / KYC)
  → Двухуровневый аудит (физический резонанс vs логическое доказательство; coverage/agreement)
  → Goal gate (блокировка только при отсутствии доказательства)
  → Пакет provenance → подписанная запись журнала (Ed25519 + Merkle)
  → Композиция ответа LLM только из проверенного контекста
```

### Гарантии уровня "decision-grade"

- **Воспроизводимость**: фиксированные seed, `temperature=0`, сортировка соседей,
  хэши снимков графа в журнале.
- **Верифицируемость**: `verify_solution` воспроизводит сохранённый снимок и
  пересчитывает вердикт; расхождение → `match=False`.
- **Честность**: `ABSTAIN` при отсутствии доказательства; `DIVERGENT` при
  расхождении физики и логики; веб/LLM-факты помечаются как гипотезы.
