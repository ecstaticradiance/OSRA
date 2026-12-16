# Security Policy

---

## English

### Reporting a vulnerability

If you discover a security vulnerability in OSRA, please report it privately:

- **Email**: create an issue with the label `security` or contact the maintainers
  directly via GitHub (preferred: open a *private advisory* on the repository).
- **Do not** open a public issue for unreleased vulnerabilities.

We commit to:

- Acknowledging receipt within **72 hours**.
- Providing an assessment and remediation timeline within **5 business days**.

### Security posture

- **Authentication/Authorization**: RBAC roles, OIDC interface, sessions with TTL
  and hashed tokens; multi-tenant isolation enforced at the repository level.
- **Provenance**: append-only ledger (WORM), SHA-256 hash chain, Ed25519 signatures,
  Merkle anchors; any mutation breaks the chain and is detected by `verify_chain()`.
- **LLM usage**: the model is treated as an untrusted sensor; outputs are confined
  to verified context, inputs are filtered against prompt-injection patterns.
- **Dependency hygiene**: SAST (Bandit) and dependency audits run in CI.
- **Data protection**: encryption at rest (AES-256-GCM), TLS 1.3, crypto-shredding
  for data erasure.

### Supported versions

| Version | Supported |
|---|---|
| main (development) | ✅ |
| Previous tagged releases | ⚠️ best-effort |

---

## Русский

### Как сообщить об уязвимости

Если вы нашли уязвимость в OSRA, сообщите о ней приватно:

- **Email/Issues**: создайте issue с меткой `security` либо свяжитесь с
  сопровождающими напрямую (предпочтительно — приватный advisory на GitHub).
- **Не публикуйте** открытые issues для нераскрытых уязвимостей.

Мы обязуемся:

- Подтвердить получение в течение **72 часов**.
- Предоставить оценку и срок устранения в течение **5 рабочих дней**.

### Безопасность

- **Аутентификация/авторизация**: роли RBAC, интерфейс OIDC, сессии с TTL и
  хэшированными токенами; мультитенантная изоляция на уровне хранилища.
- **Provenance**: append-only журнал (WORM), SHA-256 hash-chain, подписи Ed25519,
  Merkle-якоря; любая мутация ломает цепочку и обнаруживается `verify_chain()`.
- **Использование LLM**: модель трактуется как недоверенный сенсор; выводы
  ограничены проверенным контекстом, входы фильтруются от prompt-injection.
- **Гигиена зависимостей**: SAST (Bandit) и аудит зависимостей выполняются в CI.
- **Защита данных**: шифрование at rest (AES-256-GCM), TLS 1.3, crypto-shredding
  для удаления данных.

### Поддерживаемые версии

| Версия | Поддержка |
|---|---|
| main (разработка) | ✅ |
| Предыдущие релизы | ⚠️ по возможности |
