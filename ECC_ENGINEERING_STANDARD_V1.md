# Taiwan Stock AI Dashboard — ECC Engineering Standard V1.0

This project adopts ECC-inspired engineering practices. It does **not** claim that the ECC runtime, native agents, or hooks are installed in ChatGPT.

## Required lifecycle
1. **Plan** — state the goal, scope, dependencies, files to change, rollback plan, and acceptance criteria.
2. **Research** — verify official API schemas, dates, units, licensing/attribution, and data lineage. Record unverified assumptions.
3. **Test first** — add deterministic unit/fixture tests before implementation; include regression tests for existing behavior.
4. **Implement** — make additive, isolated changes; keep V1.9.9 outputs and workflows unchanged unless explicitly approved.
5. **Review** — inspect correctness, data leakage/look-ahead bias, missing values, security, performance, and backward compatibility.
6. **Verify** — run unit tests, syntax checks, fixture integration tests, then live API and GitHub Actions checks when network/runtime permits.
7. **Record** — update changelog, test report, data limitations, and rollback instructions.

## Mandatory evidence labels
- `PASS`: command/test was actually executed and passed.
- `FAIL`: command/test was executed and failed.
- `NOT RUN`: not executed; never imply success.
- `BLOCKED`: cannot be completed due to missing credentials, network, source data, or external dependency.

## Data-quality gates
- Never substitute latest-day turnover for a 20-session average.
- Never mix market dates or markets with unverified history.
- Never infer instrument type solely from a ticker prefix or a loose name keyword. Candidate screening must be labelled as such until matched to an official security master.
- Sector groups with fewer than five eligible stocks are labelled `樣本不足`; do not present their breadth/strength as statistically robust.
- Preserve raw source values, normalized values, source endpoint, trade date, and validation outcomes.
- No scoring when the minimum history and liquidity checks have not actually run.

## Release gates
- Existing V1.9.9 baseline is preserved.
- Python tests and syntax checks pass.
- JavaScript syntax checks pass when frontend files change.
- JSON outputs pass schema/semantic validation.
- Live API checks and cloud workflow are separately reported; offline tests do not count as live verification.
- Release ZIP is integrity-tested and includes a SHA-256 digest.

## Role-based review checklist
- Architect: modularity, compatibility, rollback.
- Data engineer: source, schema, date, units, coverage, duplicates.
- Quant reviewer: leakage, score saturation, liquidity, sample size, backtest methodology.
- Security reviewer: secrets, permissions, dependencies, workflow write scope.
- QA reviewer: deterministic tests, regression, deployment evidence.
