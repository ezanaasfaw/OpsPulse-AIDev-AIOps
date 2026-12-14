# Technical configuration and environment inventory

| Item | Value / setting | Verification |
|---|---|---|
| Project name | OpsPulse - AIDev/AIOps Database Reliability | Repo contents |
| Development language | Python 3.10+; stdlib HTTP server, sqlite3, unittest | 3.13.5 in recorded experiment |
| Database | SQLite, seeded 100,000 fabricated orders | `app.initialize()` |
| Workload | 12 SQL lookups per HTTP request, 20 sample requests per stage | `app.lookup()`, `demo_run.py` |
| Detection | 5+ samples AND p95 > 25ms | `monitor.diagnose()` |
| Metrics | JSON Lines file, rolling last 20 samples | `data/metrics.jsonl` |
| Remediation | `CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id)` | `monitor.py` |
| Approval | Terminal operator must type `APPROVE` | `monitor.approve()` |
| SDK (optional) | Python `openai` SDK installed from `requirements-optional.txt` | Not installed in reference integration run |
| Operational agent model | `OPENAI_MODEL` environment variable; example `gpt-4.1-mini` | API call not executed in reference experiment |
| Development review agent | `agent_review.py`, OpenAI Responses API | Requires separately authenticated execution |
| Developer assistant used for source preparation | ChatGPT (GPT-6); direct code generation/review in conversation | Conversational involvement; not separate API transcript |
| Agent skills | No custom skills used by runtime code | N/A |
| MCP servers | None configured or required | N/A |
| Agent knowledge base | Locally included code + current metrics + schema/query plan; no external KB | `agent_review.py`/`monitor.py` |
| Deployment | Local Python or Docker Compose; default port 8000 | Container deploy not verified in evidence |
| Docker runtime | Python 3.12-slim image | Docker Engine version depends on user's machine |
| Reference test platform | Linux, Python 3.13.5, SQLite 3.46.1 | `evidence/local_demo_results.json` |
| GitHub repository | To be supplied by the account owner after upload | No URL invented |

## Prompt and approval trail

The exact AIOps agent instructions are present in `monitor.py`; the exact AIDev review prompt is present in `agent_review.py`. Running the agents adds timestamped JSON artifacts in `evidence/`. The human approval action is recorded in the local `data/incident_report.json`, which is excluded from version control to avoid including runtime data. The automated integration demo uses a scripted repair for reproducibility and **must not be passed off as a human-approved live change**.

## Security and data

There are no real customers. All requests are read-only except the explicit CLI index change. Queries are parameterized. Docker publishes port 8000 to `127.0.0.1` only. API keys are read from environment variables and excluded from Git. This design remains educational and does not provide authentication, RBAC, backup/restore, multi-user concurrency controls, audit storage, or production monitoring infrastructure.

## Post-Copilot review security/quality patch

- HTTP customer IDs must be a single ASCII decimal parameter between 0 and 9999; encoded Unicode digits and duplicates are rejected with HTTP 400.
- P95 is nearest-rank: `ceil(0.95*n)-1` on sorted samples. Samples with malformed, non-finite, or negative latency values are ignored for metrics.
- Metrics JSONL writes are synchronized with a process-local lock.
- Local Python deployment binds to `127.0.0.1` by default; set `AIOPS_HOST=0.0.0.0` only in isolated environments with network protections. Docker explicitly sets that value, while Compose publishes the host port only on loopback.
- `monitor.py plan` uses SQLite read-only mode, without creating a missing database.
- `monitor.py approve` records approval intent before SQL changes and appends an outcome to `data/approval_audit.jsonl`; report writes are replaced atomically. Already-present indexes are labeled separately from newly created indexes.
- The coding-agent prompt no longer assumes the live DB lacks the historical missing index and includes the dashboard and additional tests.
- VS Code Copilot investigation/review is a manual AI-assisted activity distinct from the unverified OpenAI API integration. Its underlying model ID was not exposed by Copilot.
- Copilot reported 10 original tests passing. This patch adds 9 regression tests, making 19 tests; locally checked on Linux. Re-run on the user's Windows computer for final verification.
