# OSRA — Modernization Roadmap

---

## English

The current implementation is a working proof-of-principle. The following
directions are planned to move it to production grade:

1. **Post-quantum signatures** — enable ML-DSA (NIST standard) behind the
   signer interface; keep Ed25519 as a legacy layer with key rotation.
2. **Persistent graph repository** — migrate from in-memory edge lists to a
   persistent graph engine (Kuzu) as the primary `GraphRepository` adapter;
   keep bounded subgraphs (Spotlight) as the working unit for reasoning.
3. **MCP integration** — expose sensors/tools through the Model Context Protocol
   so that external MCP servers can be used as first-class adapters.
4. **Horizontal scaling / PostgreSQL** — persistence for sessions, messages and
   ledger in PostgreSQL with WORM enforcement at the database level; Redis for
   caches with tenant-scoped keys.
5. **Observability** — Prometheus/Grafana dashboards, OpenTelemetry traces across
   pipeline stages, SIEM integration for audit events.
6. **Enterprise hardening** — DPIA, UK AI Playbook/cyber standards alignment,
   pen-testing before first enterprise deployment, and an open-source
   audit-verifier package.

Contributions and feedback are welcome via issues and pull requests.

---

## Русский

Текущая реализация — рабочий прототип. Следующие направления запланированы для
доведения до production-grade:

1. **Пост-квантовые подписи** — включить ML-DSA (стандарт NIST) за интерфейсом
   signer; сохранить Ed25519 как legacy-слой с ротацией ключей.
2. **Персистентный граф** — мигрировать с списков рёбер в памяти на
   персистентный графовый движок (Kuzu) как основной адаптер `GraphRepository`;
   сохранить ограниченные подграфы (Spotlight) как рабочую единицу рассуждений.
3. **Интеграция MCP** — выставить сенсоры/инструменты через Model Context
   Protocol, чтобы внешние MCP-серверы использовались как первоклассные
   адаптеры.
4. **Горизонтальное масштабирование / PostgreSQL** — персистентность сессий,
   сообщений и журнала в PostgreSQL с принудительным WORM на уровне БД; Redis
   для кэшей с tenant-scoped ключами.
5. **Наблюдаемость** — дашборды Prometheus/Grafana, трейсы OpenTelemetry по
   стадиям пайплайна, интеграция SIEM для событий аудита.
6. **Enterprise-усиление** — DPIA, соответствие UK AI Playbook/cyber standards,
   pen-test перед первым enterprise-внедрением, open-source пакет
   audit-verifier.

Вклад и обратная связь приветствуются через issues и pull requests.
