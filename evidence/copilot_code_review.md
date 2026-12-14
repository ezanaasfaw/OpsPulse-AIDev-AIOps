# OpsPulse Code Review

**Review date:** 2026-12-14
**Agent/runtime:** Copilot SDK in VS Code
**Actual model name:** Not exposed by the runtime; the underlying model identifier was unavailable to this agent.
**Review scope:** `app.py`, `monitor.py`, `agent_review.py`, `dashboard.html`, and all four test modules under `tests/`
**Change status:** No source files or database files were modified.
**Database-index status:** The database index was not removed. A separate read-only inspection found that the current database already contains `idx_orders_customer_id`.

## Review summary

The project has a useful separation between development-time review, operational monitoring, and human-approved remediation. The existing tests pass, and the test suite verifies the basic HTTP routes, mock AI interfaces, anomaly status, and query-plan transition.

The review also found several issues that the current tests do not cover:

- A malformed encoded `customer_id` can crash the request handler instead of returning a 400 response.
- P95 calculation is incorrect for several sample sizes, including 2 and 5.
- The server is unauthenticated and binds to all interfaces, permitting unauthenticated CPU/database-load requests.
- Operational approval/audit handling can become inconsistent if the database change succeeds but report writing fails.
- The AI review scope omits the dashboard and several tests.
- The current database already has the customer index, while some development-time prompts still state that it intentionally lacks one.

## Development-time findings versus operational anomaly

### Development-time findings

The findings in this section concern source behavior, tests, review tooling, or dashboard reliability. They are not evidence of the historical production/operation anomaly.

### Operational anomaly

The historical operational anomaly is the recorded database latency incident: 20 samples, mean 99.318 ms, P95 128.879 ms, and threshold 25 ms. Its likely cause was a full-table scan caused by no `customer_id` index.

The current database state is different from that historical state:

- Read-only inspection found `idx_orders_customer_id`.
- Read-only `EXPLAIN QUERY PLAN` returned:
  `SEARCH orders USING INDEX idx_orders_customer_id (customer_id=?)`.

This review did not remove or create the index. The current index may have been added by a prior approved remediation or another operator; this review cannot determine who added it.

The historical latency anomaly is therefore a separate operational event from the development-time bugs listed below.

## Findings

### High: malformed encoded customer ID crashes the HTTP request

**Location:** `app.py`, `Handler.do_GET`, `/orders` validation

`raw.isdigit()` accepts characters such as the superscript digit `²`, but `int(raw)` rejects those characters. The request handler does not catch `ValueError`, so the connection closes without a valid HTTP response.

**Reproduced evidence:** A focused temporary-server request to `/orders?customer_id=%C2%B2` caused `app.py` line 112 to raise:

```text
ValueError: invalid literal for int() with base 10: '�'
```

The client received `RemoteDisconnected`; no 400 JSON response was returned.

**Recommendation:** Parse with an explicit ASCII decimal grammar or catch conversion errors. Reject malformed values with a 400 response. Add a focused HTTP test for encoded non-ASCII digits.

### Medium: P95 calculation is incorrect for several sample sizes

**Location:** `app.py`, `latest_metrics`

The current expression:

```python
vals[max(0, int(.95*len(vals))-1)]
```

uses a lower-ranked value for several window sizes. A direct calculation found:

- 2 samples: current index 0; nearest-rank P95 index 1.
- 5 samples: current index 3; nearest-rank P95 index 4.
- 20 samples: current index 18, which is correct for nearest-rank P95.

This can understate P95 during small windows and can change anomaly classification.

**Recommendation:** Define the intended percentile method and implement it explicitly. If nearest-rank P95 is intended, use `ceil(0.95 * n) - 1`. Add tests for 2, 5, 20, and 1 sample.

### Medium: unauthenticated network-exposed service permits load amplification

**Location:** `app.py`, main server binding and `Handler.do_GET`

The service binds to `0.0.0.0` and has no authentication or authorization. `/orders` performs 12 repeated database queries and appends metrics for every request. `ThreadingHTTPServer` creates a thread per request and has no request-rate or concurrency limit.

This is especially relevant because the service is intended as a local demo. In a networked deployment, an unauthenticated client can generate database CPU, thread, file, and metrics-load amplification.

**Recommendation:** Bind to loopback by default, require explicit opt-in for non-loopback binding, and add authentication or an allowlist if network exposure is intentional. Add rate/concurrency limits for `/orders`.

### Medium: duplicate query parameters are ambiguous

**Location:** `app.py`, `/orders` query parsing

`parse_qs(...).get(...)[0]` selects only the first `customer_id`. For example, `customer_id=42&customer_id=bad` is accepted as 42. The code does not reject duplicate or multiple values.

The parameterized SQL prevents SQL injection, but ambiguous input can cause unexpected behavior and makes validation non-deterministic.

**Recommendation:** Require exactly one `customer_id` parameter and reject duplicate values with 400.

### Medium: malformed metrics can make `/metrics` fail

**Location:** `app.py`, `latest_metrics`

`latest_metrics` parses every selected line with `json.loads` without handling malformed JSON or missing `latency_ms`. A corrupted or interrupted metrics line can turn `/metrics` into a 500 response.

`/recent` already catches `ValueError` and `KeyError`, but it does not protect `latest_metrics`.

**Recommendation:** Parse metrics lines defensively, report malformed records explicitly, and decide whether to skip, quarantine, or fail the endpoint. Add tests for malformed JSON and missing fields.

### Medium: approval/audit state can diverge from database state

**Location:** `monitor.py`, `approve`

`approve` commits the index, then writes approval metadata to `incident_report.json`. There is no atomic transaction across SQLite and the JSON report. If the report write fails after the SQLite commit, the database has changed but the approval audit record does not.

The code also prints `Index created` unconditionally after `CREATE INDEX IF NOT EXISTS`. If the index already exists, the statement is a no-op but the output still says it was created.

**Recommendation:** Record a staged approval intent before the database change, then record the outcome separately. Check `sqlite_master` before and after the change and distinguish `created`, `already_present`, and `failed`. Require a human to review the exact SQL and resulting plan.

### Medium: AI review scope omits dashboard and several tests

**Location:** `agent_review.py`, `files` list

The live review agent reads only:

- `app.py`
- `monitor.py`
- `tests/test_project.py`
- `tests/test_http.py`

It omits `dashboard.html`, `tests/test_dashboard.py`, and `tests/test_agent_contract.py`. This means the review cannot inspect the dashboard security/reliability surfaces or the tests for approval and AI interface behavior.

**Recommendation:** Include every requested review surface or explicitly document the excluded files. Ensure the review payload is complete and bounded.

### Medium: AI inputs contain stale database-state claims

**Location:** `monitor.py`, `diagnose` AI input; `agent_review.py`, review prompt

`monitor.py` tells the AI that the environment intentionally has no customer index. `agent_review.py` says the database deliberately lacks the index for a later incident. The current database now has `idx_orders_customer_id`.

This stale claim can make an AI review or operational analysis reason from a false premise.

**Recommendation:** Derive schema/index facts from the current database or remove hardcoded state claims. If a historical scenario must be preserved, label it as historical and use a separate fixture/database.

### Low: SQLite plan helper can create a missing database

**Location:** `monitor.py`, `explain_query_plan`

`sqlite3.connect(DB)` opens in read-write/create mode. If the database file is missing, `monitor.py plan` can create an empty database before failing on the missing table. This is a side effect for a diagnostic command.

**Recommendation:** Open diagnostic query-plan connections in read-only URI mode. Surface a missing database as an explicit error instead of creating one.

### Low: dashboard uses `innerHTML` for server-sourced incident text

**Location:** `dashboard.html`, `refresh`

The dashboard inserts incident evidence and suspected cause with `innerHTML`. Current `monitor.py` values are fixed and the `/incident` endpoint exposes only selected fields, so current remote exploitability is limited. However, this remains a stored-XSS sink if incident report contents become model-controlled or are modified by a local operator.

**Recommendation:** Use `textContent` for incident text, or sanitize with a trusted HTML sanitizer. Do not insert arbitrary report fields as HTML.

### Low: dashboard response omits HTML Content-Type

**Location:** `app.py`, dashboard response branch

The dashboard response sends status 200 and body bytes but does not set `Content-Type: text/html; charset=utf-8`. The browser may rely on MIME sniffing.

**Recommendation:** Set an explicit HTML Content-Type and `X-Content-Type-Options: nosniff`.

### Low: concurrent metrics writes are not synchronized

**Location:** `app.py`, `lookup`

The HTTP server is multithreaded, while `lookup` opens the metrics file independently for each request and appends JSONL. There is no application-level lock or atomic append helper.

This review did not reproduce interleaving, and the existing tests do not cover concurrent writes. It remains a reliability risk, particularly for interrupted writes or different Windows file-sharing behavior.

**Recommendation:** Serialize metrics writes with a process-local lock or use a dedicated writer/queue. Add a concurrent-writer test on Windows.

### Low: schema initialization is not fully validated

**Location:** `app.py`, `initialize`

`initialize` creates the expected table if absent, but it does not verify that an existing `orders` table has the expected columns/types or that required indexes are present. It only checks row count. A database with a compatible table name but incompatible schema can pass initialization and fail later in lookup.

**Recommendation:** Validate the existing schema and fail explicitly with a clear diagnostic if it is incompatible. Keep index remediation separate and human-approved.

## Tests and actions performed

The following actions were actually performed:

- Read `app.py`, `monitor.py`, `agent_review.py`, `dashboard.html`, and all test modules.
- Ran:

  ```text
  python -m unittest discover -s tests -v
  ```

- Result: 10 tests ran and passed in 1.792 seconds.
- Ran a focused temporary-server reproduction of `/orders?customer_id=%C2%B2`; it reproduced the uncaught `ValueError` and closed the connection.
- Ran direct calculations for P95 indices at 2, 5, and 20 samples.
- Ran a read-only SQLite inspection of the current database:
  - `idx_orders_customer_id` exists.
  - Query plan uses `SEARCH orders USING INDEX idx_orders_customer_id (customer_id=?)`.

No test or command created or removed the current database index. The test suite used temporary databases for its query-plan transition tests.

## Test gaps

The existing tests do not cover:

- encoded non-ASCII digits in `customer_id`;
- duplicate `customer_id` parameters;
- P95 behavior for 1, 2, or 5 samples;
- malformed metrics JSON or missing fields;
- concurrent metrics writes;
- dashboard JavaScript behavior and response headers;
- malformed incident report content;
- a missing database file in `monitor.py plan`;
- approval metadata failure after an index commit;
- the live OpenAI API (the tests use mock interfaces);
- the full `agent_review.py` payload scope.

## Human approval required

No remediation was applied. Human approval is required for any source-code change or database remediation.

In particular:

- Do not remove the existing `idx_orders_customer_id`.
- Review and approve any change to `/orders` validation.
- Review and approve any change to P95 semantics.
- Review and approve any network exposure or authentication change.
- Review and approve any database schema/index change separately from source-code changes.
- If an operational remediation is proposed, preserve the before-plan, exact SQL, approval identity/time, after-plan, and fresh recovery metrics.
