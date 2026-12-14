# Final Project Report

**OpsPulse: AI-Assisted Detection and Recovery of a Database Performance Bottleneck**  
**AIDev–AIOps Project | University of St. Thomas**  
**Prepared by:** Ezana Asfaw  
**Date:** December 14, 2026  
**Repository:** Insert the actual GitHub URL after publishing the supplied source code (not yet published by the project package).  
**Deployment:** Local Python HTTP service with optional Docker Compose. Public AWS deployment is not claimed.

## Abstract

This project develops an end-to-end reliability workflow linking AI-assisted software development with software operations. A Python HTTP web service presents a customer-order lookup interface backed by a SQLite database containing 100,000 synthetic orders. The development stage includes code review, Windows SQLite connection lifecycle fixes, input validation, tests, and a separately configurable AI code-review agent. During operation, a purposely unindexed `customer_id` query produces elevated lookup latency. The application records timings, exposes a dashboard, and a monitor raises an anomaly when at least five requests are available and their rolling 95th-percentile latency exceeds 25 ms. The AIOps component can submit live evidence to an OpenAI model for a diagnostic explanation when authenticated credentials are supplied. Crucially, database changes require an explicit human confirmation.

The reference integration run on December 14, 2026 produced an initial query plan of `SCAN orders` and a mean query time of **49.250 ms** across 20 requests. After a test-only index change, the plan shifted to `SEARCH orders USING INDEX idx_orders_customer_id` and the average was **0.406 ms**, a **121.31x** improvement and **99.18%** reduction. The alert transitioned from ANOMALY to NORMAL. This is a measured local integration result; the recorded run used deterministic monitoring, **not an authenticated live LLM API call**. The distinction is maintained throughout the report.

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

A conversational AI assistant was used during the project preparation and testing. An earlier Windows execution produced `PermissionError: [WinError 32]` while removing a temporary SQLite file. Code changes explicitly close SQLite connections in `finally` blocks or `contextlib.closing`, preventing resource handles from lingering during tests. This incident arose during development, not as the runtime AIOps use case. The final source also validates `customer_id` as an integer from 0 to 9999, uses a SQL parameter rather than string interpolation, and includes tests for malformed inputs, metrics, the dashboard file, index behavior, and refusal of a non-approved change.

`agent_review.py` implements an independent development-stage model-review command. It sends the actual application and test source files to a configured OpenAI model, requesting prioritized findings about validation, Windows connection cleanup, correctness, concurrency, and testing. The agent is **advisory only**: it does not patch source or bypass human review. The exact agent instruction is retained in source and is included with a second VS Code Copilot prompt set in `docs/AI_CODING_PROMPTS.md`.

**Provenance boundary.** The project was authored with ChatGPT assistance, but the reference run did not authenticate the separately integrated `agent_review.py` call. Therefore, the existence of executable code for that integration is not reported as a completed external-model review. Actual output, model selection, and operator acceptance can be recorded in `evidence/live_ai_code_review.json` when run by the repository owner.

## 4. AIOps stage: runtime incident scenario

The runtime sequence begins by launching the web application without an index on `orders.customer_id`. A controlled workload issues 20 distinct customer lookups; each request intentionally repeats the query 12 times internally so the delay is visible on ordinary student hardware. Because the column is not indexed, `EXPLAIN QUERY PLAN` returns `SCAN orders` and the rolling p95 exceeds the 25 ms threshold. The monitor produces an ANOMALY incident and suggests a schema change, with a reminder that the cause should be verified by the query plan rather than inferred from latency alone.

The approved repair is a single index. Creating the index changes SQLite's query strategy to a more targeted lookup without changing the application's SQL statement. In the normal live path, entering `APPROVE` is required before execution. The operator then reruns 20 requests so the rolling metrics window contains only after-state samples, and confirms that the new p95 no longer triggers the threshold.

The real model analysis path is implemented as an optional OpenAI Responses API call. It receives the telemetry, SQL schema, query and environmental context. No unsupported claim is made that the model applied the change or that an API request was executed during the saved reference benchmark. This separates automated performance measurement, deterministic incident triggers, model-generated suggestions, and human-approved change control.

## 5. Results and quantitative evaluation

| Measure | Before index | After index |
|---|---:|---:|
| Number of requests | 20 | 20 |
| Mean latency (ms) | 49.250 | 0.406 |
| P95 latency (ms) | 62.198 | 0.681 |
| Minimum (ms) | 38.980 | 0.279 |
| Maximum (ms) | 70.445 | 0.715 |
| Monitor state | ANOMALY | NORMAL |
| Query plan | SCAN orders | SEARCH USING INDEX |

**Observed speedup:** 121.31x (mean before / mean after). **Observed latency reduction:** 99.18%. The reduction is specific to the recorded environment, dataset, repeated workload, and sampling method. It should not be generalized to production or cloud systems.

**Execution environment:** Linux-6.18.64-x86_64-with-glibc2.41; Python 3.13.5; SQLite 3.46.1; UTC timestamp 2026-12-14T18:42:48.834720+00:00. The complete individual values, query plans, threshold evidence and recorded status are available in `evidence/local_demo_results.json`. Tests passed locally: **10 of 10** (Python `unittest`). GitHub CI is configured for Windows/Linux but no remote GitHub Actions execution is claimed prior to repository publication.

## 6. Deployment, testing and operations

The default deployment is a local Python service bound to port 8000 and viewed through the browser. A Dockerfile and Docker Compose configuration are provided as an alternate host-isolated deployment with `./data` mounted as persistent local storage. The Docker port is exposed only to `127.0.0.1`. The monitored service, dashboard and evidence are implemented; **Docker execution and AWS/public-cloud hosting have not been verified in this report's reference experiment**.

The test suite covers healthy and malformed requests, metrics generation, missing routes, database seeding, incident status, the existence of the dashboard, index query-plan transition, and refusal/acceptance of a schema change. SQLite connections are explicitly closed to address Windows filesystem semantics. The reproducible `demo_run.py` integration check exercises the before/after lifecycle through a running HTTP server rather than only calling functions directly.

## 7. AWS Well-Architected design rationale

This example draws on two AWS Well-Architected principles without claiming to be deployed on AWS. **Operational excellence** emphasizes visibility into operations, incident response and continuous improvement, motivating the incident record, approval step, and recovery check. **Performance efficiency** motivates measuring response latency and changing the database access path when the workload makes the current design inefficient. SQLite's `EXPLAIN QUERY PLAN` allows an observed `SCAN` vs `SEARCH` comparison, providing stronger evidence than inference from a slow HTTP response alone.

The implementation deliberately does not extend to AWS RDS, read replicas, load balancers, autoscaling, or multi-tenant access, since those services would add cost and complexity unrelated to demonstrating one specific anti-pattern. The limitation is disclosed instead of presenting the local demo as a cloud architecture.

## 8. Risks, limitations, and future improvements

- **Artificial workload:** twelve repeated queries per request exaggerate the timing contrast; production traffic patterns would require a representative load profile.
- **Small local environment:** one server and one SQLite database cannot demonstrate distributed tracing, auto scaling, high availability, or real incident routing.
- **Fixed threshold:** a p95 limit of 25 ms is effective for the controlled scenario but would need calibration or learned baselines in production.
- **Agent connectivity:** an OpenAI API key, supported model and SDK are required for an authenticated live AI analysis. No external-model response is included in the reference integration evidence.
- **LLM reliability:** suggested causes may be mistaken. Operator verification through query plans and tests is essential.
- **Governance:** the `APPROVE` prompt provides a safe educational gate but is not enterprise RBAC or an auditable change-control system.
- **Data protection:** only synthetic data is used. API keys are read from environment variables and intentionally excluded from the repository.
- **Platform verification:** test evidence was generated on Linux; the owner's Windows/Python 3.14 execution must be rerun locally.

The next engineering steps would be richer telemetry, automatic baseline learning, persistent incident audit storage, staged rollouts, a true multi-service architecture, and a managed database deployment if the scope were expanded.

## 9. Conclusion

The implemented OpsPulse prototype supports a defensible operational story: a healthy-looking application develops slow response times, monitoring detects the deviation, a query plan supports a database-index hypothesis, a human reviews the repair, and a new workload verifies recovery. The reference integration data shows an improvement from 49.250 to 0.406 ms mean latency and an alert transition from ANOMALY to NORMAL. The packaged source also implements separate AI-review and AI-incident interfaces, but actual authenticated model invocations must be completed and documented by the account owner before describing them as successfully demonstrated in class. This approach makes the strengths and unfinished account-dependent parts of the project explicit.

## References

1. University of St. Thomas, *AIDev-AIOps Project*, assignment handout supplied by the instructor (4 pp., accessed December 14, 2026).
2. Amazon Web Services, *AWS Well-Architected Framework - Operational Excellence*, https://docs.aws.amazon.com/wellarchitected/latest/framework/operational-excellence.html (accessed December 14, 2026).
3. Amazon Web Services, *AWS Well-Architected Framework - Monitor, test, and improve workload performance*, https://docs.aws.amazon.com/wellarchitected/latest/framework/perf05.html (accessed December 14, 2026).
4. SQLite, *EXPLAIN QUERY PLAN*, https://www.sqlite.org/eqp.html (accessed December 14, 2026).
5. Python Software Foundation, *sqlite3 — DB-API 2.0 interface for SQLite databases*, https://docs.python.org/3/library/sqlite3.html (accessed December 14, 2026).
6. Docker, *docker compose up*, https://docs.docker.com/reference/cli/docker/compose/up/ (accessed December 14, 2026).
7. OpenAI, *Responses API*, https://platform.openai.com/docs/api-reference/responses (accessed December 14, 2026).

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

## Appendix B. Agent, model, skill, MCP and knowledge-base inventory

- Developer assistant used for preparation: ChatGPT, GPT-6, conversational code assistance; verified source and tests, no separate external API log claimed.
- AIDev model-capable component: `agent_review.py` using an OpenAI Responses API `OPENAI_MODEL` environment variable, example `gpt-4.1-mini`; not invoked in the packaged reference run.
- AIOps model-capable component: `monitor.py check --ai`, same configuration; not invoked in the packaged reference run.
- Human approval: typed confirmation `APPROVE` for operational schema changes; unit-tested both rejection and acceptance cases.
- MCP servers: none in runtime; agent skills: none in runtime; external knowledge base: none. Grounding material is the source code, application telemetry, SQLite schema and query plans.
