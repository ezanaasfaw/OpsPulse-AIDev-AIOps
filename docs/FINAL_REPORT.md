# Final Project Report

**OpsPulse: AI-Assisted Detection and Recovery of a Database Performance Bottleneck**  
**AIDev–AIOps Project | University of St. Thomas**  
**Prepared by:** Ezana Asfaw  
**Date:** December 14, 2026  
**Repository:** https://github.com/ezanaasfaw/OpsPulse-AIDev-AIOps (public; main branch pushed December 14, 2026, as confirmed by the operator).  
**Deployment:** Local Python HTTP service verified on the operator's Windows computer; optional Docker Compose not independently verified. No public AWS deployment claimed.

## Abstract

This project develops an end-to-end reliability workflow linking AI-assisted software development with software operations. A Python HTTP web service presents a customer-order lookup interface backed by a SQLite database containing 100,000 synthetic orders. The development stage includes code review, Windows SQLite connection lifecycle fixes, input validation, tests, and a separately configurable AI code-review agent. During operation, a purposely unindexed `customer_id` query produces elevated lookup latency. The application records timings, exposes a dashboard, and a monitor raises an anomaly when at least five requests are available and their rolling 95th-percentile latency exceeds 25 ms. The AIOps component can submit live evidence to an OpenAI model for a diagnostic explanation when authenticated credentials are supplied. Crucially, database changes require an explicit human confirmation.

The earlier isolated Linux reference integration run on December 14, 2026 produced an initial query plan of `SCAN orders` and a mean query time of **49.250 ms** across 20 requests. After a test-only index change, the plan shifted to `SEARCH orders USING INDEX idx_orders_customer_id` and the average was **0.406 ms**, a **121.31x** improvement and **99.18%** reduction. The alert transitioned from ANOMALY to NORMAL. In a separate Windows live demonstration, 20 requests yielded 99.318 ms mean and 128.879 ms p95 before the index, versus 3.339 ms mean and 5.353 ms p95 afterward (29.74x mean speedup). These are distinct measured experiments. The alert is rule-based; the user also completed separate, manual VS Code Copilot investigation and code review, with evidence in the repository. An authenticated OpenAI Responses API request was attempted but failed with a 429 no-credits response; no successful in-process LLM API call is claimed.

## 1. Project motivation and problem definition

A website can pass development checks but still degrade under actual requests. The SQL statement `SELECT id, customer_id, product, amount FROM orders WHERE customer_id = ?` is logically correct and parameterized, but it becomes inefficient when the database lacks an index on the filtered column. SQLite may scan the entire order table to retrieve a small number of matching rows. This is an anti-pattern in the intended workload, and it is deliberately retained at deployment for the operational investigation.

The goal is to demonstrate five observable behaviors: (1) a working service; (2) telemetry and anomaly detection; (3) a defensible diagnosis of an operational issue; (4) a **human-controlled** remediation; and (5) post-change performance verification. The project also separates improvements discovered during software development from failures discovered only after runtime monitoring, reflecting the supplied AIDev-AIOps assignment.

## 2. System design and architecture

**Application layer.** `app.py` uses Python's `ThreadingHTTPServer` and parameterized SQLite queries. It seeds 100,000 synthetic order records on the first launch. `dashboard.html` provides a responsive operator view at `/`. The service exposes `/health`, `/orders?customer_id=42`, `/metrics`, `/recent`, `/plan`, and `/incident`.

**Telemetry layer.** Each customer lookup is timed using `time.perf_counter()`. Individual latencies are appended to `data/metrics.jsonl`. The `/metrics` endpoint summarizes the latest 20 values with mean and p95 statistics. The `/recent` route powers the dashboard bars.

**Detection and investigation.** The `monitor.py` CLI fetches runtime measurements. Its configured condition is `samples >= 5 and p95_ms > 25`. It creates a JSON incident with a timestamp, evidence string, suspected cause and an index recommendation. This threshold rule is transparent and reproducible; it is not presented as artificial intelligence. When `--ai` is enabled and an alert is active, the code calls OpenAI Responses API to produce an advisory diagnosis. The prompt asks for evidence, hypotheses, validation with `EXPLAIN QUERY PLAN`, risk awareness and no automatic deployment.

**Human approval and repair.** The monitor prints the intended SQL and original SQLite query plan. It executes `CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id)` only if the operator types the literal confirmation `APPROVE`. The resulting plan and approval timestamp are written to the incident record. There is no remote approval endpoint, which reduces the scope of unintended writes in this small prototype.

**Reproducibility.** `demo_run.py` creates a temporary server and database, generates 20 before-state requests, checks the alert, applies the known index in the test-only environment, and generates 20 after-state requests. It writes a complete JSON result without touching the live user's database. This scripted test does *not* prove that a human approved the classroom change; a separate manual CLI path is tested and demonstrated.

### Architecture diagram

```text
AI code reviewer (advisory) -> Developer review -> Working source + unit tests
                                      |
                                      v
Browser dashboard <-> Python HTTP application <-> SQLite orders database
                                      |
                                      v
                          Request latency events (JSONL)
                                      |
                                      v
                      Rule alert + optional LLM investigation
                                      |
                                      v
                          Human reviews index proposal
                                      |
                                      v
                     APPROVE -> SQLite index -> new metrics
```

## 3. AIDev stage: coding assistance and design decisions

A conversational AI assistant was used during the project preparation and testing. An earlier Windows execution produced `PermissionError: [WinError 32]` while removing a temporary SQLite file. Code changes explicitly close SQLite connections in `finally` blocks or `contextlib.closing`, preventing resource handles from lingering during tests. This incident arose during development, not as the runtime AIOps use case. The corrected source validates exactly one ASCII-decimal `customer_id` in the range 0 to 9999, uses parameterized SQL, and includes tests for malformed inputs, metrics, dashboard routes, index behavior, the approval gate, and defects identified by Copilot. The application now binds to 127.0.0.1 by default and handles metrics more defensively.

`agent_review.py` implements an independent development-stage model-review command. It sends the actual application and test source files to a configured OpenAI model, requesting prioritized findings about validation, Windows connection cleanup, correctness, concurrency, and testing. The agent is **advisory only**: it does not patch source or bypass human review. The exact agent instruction is retained in source and is included with a second VS Code Copilot prompt set in `docs/AI_CODING_PROMPTS.md`.

**Provenance boundary.** ChatGPT assisted with implementation, while VS Code Copilot actually reviewed the operator's project in two manual sessions. Copilot saved `evidence/copilot_investigation.md` and `evidence/copilot_code_review.md`. Its underlying model identifier was not exposed by the runtime. The independent `agent_review.py` OpenAI API interface remains an implemented but unverified external-model integration; its successful invocation is not claimed.

## 4. AIOps stage: runtime incident scenario

The runtime sequence begins by launching the web application without an index on `orders.customer_id`. A controlled workload issues 20 distinct customer lookups; each request intentionally repeats the query 12 times internally so the delay is visible on ordinary student hardware. Because the column is not indexed, `EXPLAIN QUERY PLAN` returns `SCAN orders` and the rolling p95 exceeds the 25 ms threshold. The monitor produces an ANOMALY incident and suggests a schema change, with a reminder that the cause should be verified by the query plan rather than inferred from latency alone.

The approved repair is a single index. Creating the index changes SQLite's query strategy to a more targeted lookup without changing the application's SQL statement. In the normal live path, entering `APPROVE` is required before execution. The operator then reruns 20 requests so the rolling metrics window contains only after-state samples, and confirms that the new p95 no longer triggers the threshold.

The optional automated model analysis path is implemented as an OpenAI Responses API call, but an attempted authenticated call in the Windows environment was rejected due to insufficient API credits (HTTP 429). Instead, the operator used VS Code Copilot to inspect `app.py`, `monitor.py`, the current incident report, the query plan and captured metrics. Copilot produced an advisory investigation and review, and did not autonomously change the running database. This distinction separates deterministic alert detection, an out-of-band AI-assisted investigation, human change control, and measured recovery. The report does not imply that Copilot was triggered by the running service.

## 5. Results and quantitative evaluation

### 5.1 Operator's Windows demonstration (primary classroom evidence)

| Measure | Before index | After index |
|---|---:|---:|
| Number of lookup samples | 20 | 20 |
| Mean latency (ms) | 99.318 | 3.339 |
| P95 latency (ms) | 128.879 | 5.353 |
| Alert threshold (ms) | 25 | 25 |
| Monitor state | ANOMALY | NORMAL |
| Query plan | SCAN orders | SEARCH USING INDEX |

The Windows mean latency improved by **29.74x**, equivalent to a **96.64% reduction**. The operator observed these values directly in the running service and `monitor.py check` output on December 14, 2026. The repaired database has `idx_orders_customer_id`, confirmed by `monitor.py plan`. The review did not establish the identity of the person/process that first added the index, so this report does not attribute the schema change beyond the observed final state. The application itself requires typed approval for the live remediation command.

### 5.2 Earlier isolated Linux reference benchmark

| Measure | Before index | After index |
|---|---:|---:|
| Number of requests | 20 | 20 |
| Mean latency (ms) | 49.250 | 0.406 |
| P95 latency (ms) | 62.198 | 0.681 |
| Minimum (ms) | 38.980 | 0.279 |
| Maximum (ms) | 70.445 | 0.715 |
| Monitor state | ANOMALY | NORMAL |
| Query plan | SCAN orders | SEARCH USING INDEX |

**Reference-only speedup:** 121.31x (mean before / mean after). **Reference latency reduction:** 99.18%. The reduction is specific to the recorded environment, dataset, repeated workload, and sampling method. It should not be generalized to production or cloud systems.

**Execution environment:** Linux-6.18.64-x86_64-with-glibc2.41; Python 3.13.5; SQLite 3.46.1; UTC timestamp 2026-12-14T18:42:48.834720+00:00. The complete Linux reference individual values, query plans, and recorded status are available in `evidence/local_demo_results.json`. The operator reported **19 of 19 automated tests passed on Windows** after applying Copilot-driven fixes. GitHub Actions is configured for Windows and Linux, but the remote workflow outcome was not verified for this report.

## 6. Deployment, testing and operations

The default deployment is a local Python service bound to port 8000 and viewed through the browser. A Dockerfile and Docker Compose configuration are provided as an alternate host-isolated deployment with `./data` mounted as persistent local storage. The Docker port is exposed only to `127.0.0.1`. The monitored service, dashboard and evidence are implemented; **Docker execution and AWS/public-cloud hosting have not been verified in this report's reference experiment**.

The 19-test suite covers healthy and malformed requests, metrics generation, missing routes, database seeding, incident status, dashboard delivery, index query-plan transition, approval refusal/acceptance, and the post-review regressions. SQLite connections are explicitly closed to address Windows filesystem semantics. The reproducible `demo_run.py` integration check exercises the before/after lifecycle through a running HTTP server rather than only calling functions directly.

## 7. AWS Well-Architected design rationale

This example draws on two AWS Well-Architected principles without claiming to be deployed on AWS. **Operational excellence** emphasizes visibility into operations, incident response and continuous improvement, motivating the incident record, approval step, and recovery check. **Performance efficiency** motivates measuring response latency and changing the database access path when the workload makes the current design inefficient. SQLite's `EXPLAIN QUERY PLAN` allows an observed `SCAN` vs `SEARCH` comparison, providing stronger evidence than inference from a slow HTTP response alone.

The implementation deliberately does not extend to AWS RDS, read replicas, load balancers, autoscaling, or multi-tenant access, since those services would add cost and complexity unrelated to demonstrating one specific anti-pattern. The limitation is disclosed instead of presenting the local demo as a cloud architecture.

## 8. Risks, limitations, and future improvements

- **Artificial workload:** twelve repeated queries per request exaggerate the timing contrast; production traffic patterns would require a representative load profile.
- **Small local environment:** one server and one SQLite database cannot demonstrate distributed tracing, auto scaling, high availability, or real incident routing.
- **Fixed threshold:** a p95 limit of 25 ms is effective for the controlled scenario but would need calibration or learned baselines in production.
- **Agent connectivity:** The OpenAI in-process model call was attempted but rejected because the account had no API credits; Copilot was used separately for a manual AI-assisted investigation and code review. The running monitoring system itself is still rule-based.
- **LLM reliability:** suggested causes may be mistaken. Operator verification through query plans and tests is essential.
- **Governance:** the `APPROVE` prompt provides a safe educational gate but is not enterprise RBAC or an auditable change-control system.
- **Data protection:** only synthetic data is used. API keys are read from environment variables and intentionally excluded from the repository.
- **Platform verification:** The original reference benchmark ran on Linux. The owner later ran the corrected project and confirmed all 19 tests passed on Windows with Python 3.14. Remote CI results and Docker execution remain unverified.

The next engineering steps would be richer telemetry, automatic baseline learning, persistent incident audit storage, staged rollouts, a true multi-service architecture, and a managed database deployment if the scope were expanded.

## 9. Conclusion

The implemented OpsPulse prototype supports a defensible operational story: a healthy-looking application develops slow response times, monitoring detects the deviation, a query plan supports a database-index hypothesis, a human reviews the repair, and a new workload verifies recovery. The operator's Windows demonstration showed an improvement from 99.318 to 3.339 ms mean latency (29.74x) and an alert transition from ANOMALY to NORMAL; the earlier Linux benchmark is retained separately for reproducibility. Both a Copilot operational investigation and a distinct development-time Copilot code review were completed. The source implements independent API-based AI-review and incident interfaces, but their live OpenAI invocation did not succeed because the account had no credits. The delivered workflow is therefore a working local monitoring/remediation demonstrator with manual AI-assisted review, not a fully autonomous integrated LLM operations service. This approach makes the strengths and unfinished account-dependent parts of the project explicit.

## 10. Copilot-assisted investigation and post-review remediation

**Operational investigation.** After 20 Windows requests, `monitor.py check` reported mean 99.318 ms, P95 128.879 ms, and `ANOMALY` against a 25 ms threshold. The operator submitted this evidence and the actual application source to VS Code Copilot in a read-only analysis prompt. The investigation recommended checking SQLite's query plan and adding an index on `orders(customer_id)` subject to human approval. The operator saved its result in `evidence/copilot_investigation.md`. Copilot was used interactively, rather than being invoked automatically from the application's monitoring command.

**Development-time code review.** In a separate Copilot session, the agent inspected the application, monitor, dashboard and test code; its report is preserved in `evidence/copilot_code_review.md`. It reproduced an uncaught malformed-ID HTTP error, found nearest-rank P95 indexing errors for small windows, and flagged unnecessary network exposure, duplicate query parameters, unsafe HTML injection of incident text, unguarded metrics parsing, approval-audit risks and other reliability concerns. Copilot reported that no source or database changes were applied during its review and that the exact underlying model identifier was unavailable.

**Human-reviewed implementation fixes.** A separate patch incorporated strict ASCII input validation, correct nearest-rank P95, defensive metrics reads, synchronized metric writes, loopback-only default binding, `textContent` for incident text, explicit response headers, read-only plan inspection, and an append-only approval-audit intent/outcome workflow. Nine regression tests were added. The operator subsequently reported **19 passing automated tests** on Windows. The preserved original Copilot review remains valid as a finding record; the changes are documented in `docs/CODE_REVIEW_REMEDIATION.md`.

**Model, skills, MCP, and knowledge base.** The Copilot SDK in VS Code did not expose the underlying model name. The local operational project uses no external MCP server or custom agent skill. The evidence inputs were repository code, the JSON incident report, telemetry and SQLite query plans; no separate vector database or external knowledge base is used. The runtime's configurable OpenAI model is an optional interface, not a verified live model call.

**GitHub publication.** The operator published the `main` branch to https://github.com/ezanaasfaw/OpsPulse-AIDev-AIOps on December 14, 2026, with Python source, tests, dashboard, reports and evidence files. This publication is distinct from cloud hosting: the app itself was demonstrated as a local Windows web service.

## References

1. University of St. Thomas, *AIDev-AIOps Project*, assignment handout supplied by the instructor (4 pp., accessed December 14, 2026).
2. Amazon Web Services, *AWS Well-Architected Framework - Operational Excellence*, https://docs.aws.amazon.com/wellarchitected/latest/framework/operational-excellence.html (accessed December 14, 2026).
3. Amazon Web Services, *AWS Well-Architected Framework - Monitor, test, and improve workload performance*, https://docs.aws.amazon.com/wellarchitected/latest/framework/perf05.html (accessed December 14, 2026).
4. SQLite, *EXPLAIN QUERY PLAN*, https://www.sqlite.org/eqp.html (accessed December 14, 2026).
5. Python Software Foundation, *sqlite3 — DB-API 2.0 interface for SQLite databases*, https://docs.python.org/3/library/sqlite3.html (accessed December 14, 2026).
6. Docker, *docker compose up*, https://docs.docker.com/reference/cli/docker/compose/up/ (accessed December 14, 2026).
7. OpenAI, *Responses API*, https://platform.openai.com/docs/api-reference/responses (accessed December 14, 2026).
8. Ezana Asfaw, *OpsPulse-AIDev-AIOps* source repository, https://github.com/ezanaasfaw/OpsPulse-AIDev-AIOps (published December 14, 2026).
9. VS Code Copilot code review, *OpsPulse Code Review*, December 14, 2026, `evidence/copilot_code_review.md` in the repository.
10. VS Code Copilot operational analysis, `evidence/copilot_investigation.md` in the repository, December 14, 2026.

## Appendix A. Commands for reproducibility

```powershell
python -m unittest discover -s tests -v
python demo_run.py
python app.py
# From a separate terminal:
python monitor.py plan
python load_test.py --requests 20
python monitor.py check
python monitor.py check --ai  # only with a configured API key
python monitor.py approve     # operator must type APPROVE
python load_test.py --requests 20
python monitor.py check
```
