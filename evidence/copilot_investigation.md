# OpsPulse Database Anomaly Investigation

**Investigation date:** 2026-12-14
**Agent/model:** Copilot SDK in VS Code (underlying model identifier not exposed by the runtime)
**Analysis mode:** Read-only investigation; no code or database changes made
**Approval status:** Human approval required before remediation

## Executive conclusion

The recorded latency anomaly is consistent with an inefficient SQLite lookup caused by the absence of an index on `orders.customer_id`. A read-only inspection confirms that `orders` has no index and that `EXPLAIN QUERY PLAN` reports `SCAN orders` for the lookup. The recommended remediation is to create `idx_orders_customer_id` on `orders(customer_id)`, but it must be applied only after explicit human approval.

## Observations

The following facts came directly from the requested files or read-only database inspection:

- `data/incident_report.json` records 20 samples, mean latency 99.318 ms, P95 latency 128.879 ms, and a 25 ms threshold.
- The incident report status is `ANOMALY`, and its `suspected_cause` identifies a missing index on `orders.customer_id` as a hypothesis.
- `app.py` performs repeated lookups with:
  `SELECT id,customer_id,product,amount FROM orders WHERE customer_id=?`.
- `app.py`'s `/plan` endpoint executes:
  `EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id=?`.
- `monitor.py` proposes:
  `CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id)`.
- `monitor.py` requires explicit human approval before applying the index.
- The database schema is:
  `CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, product TEXT NOT NULL, amount REAL NOT NULL)`.
- A read-only SQLite inspection found 100,000 rows and no indexes on `orders`.
- The read-only query plan for `customer_id=42` is:
  `[(2, 0, 216, 'SCAN orders')]`.
- The plan's `SCAN orders` detail means SQLite scans the table rather than seeking a `customer_id` index.
- `monitor.py`'s default AI model, when `--ai` is explicitly requested, is `gpt-4.1-mini`; this investigation did not invoke that API or use `--ai`.

## Hypotheses

- **Supported by observations:** The missing `customer_id` index is the likely root cause of the elevated lookup latency. The 100,000-row table scan and the measured P95 of 128.879 ms are consistent with that diagnosis.
- **Not yet proven:** The exact per-request CPU/IO cost attributable to the table scan has not been measured separately from other process or host effects.
- **Not yet proven:** Other database or host bottlenecks may contribute to latency, although the confirmed full-table scan is a direct and specific explanation for the anomaly.

## Root cause

The query predicate filters on `orders.customer_id`, but the table has no index for that column. SQLite therefore uses `SCAN orders`, checking rows until it finds matches. For a 100,000-row table, this produces a large amount of unnecessary work for each lookup. The recorded mean latency (99.318 ms) and P95 latency (128.879 ms) are both far above the 25 ms threshold, and the P95 exceeds the threshold by 103.879 ms.

The root-cause finding is that the lookup has no usable index on `customer_id`; the missing index is not merely a hypothesis after the read-only query plan was inspected.

## Recommended remediation

After explicit human approval, create the following index:

```sql
CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id);
```

This is the specific remediation proposed by `monitor.py`. It gives SQLite a B-tree lookup path for `WHERE customer_id=?`. Because `SELECT *` requests all table columns, SQLite will use the index to find matching row IDs and then retrieve the table rows; the plan should be `SEARCH orders USING INDEX idx_orders_customer_id (customer_id=?)` rather than `SCAN orders`.

Do not apply this remediation automatically. The operator should review the before-plan, approve the exact SQL, run it during an appropriate maintenance window, and retain the after-plan and recovery evidence.

## Risks and safeguards

- **Write overhead:** Every insert, update, or delete of `customer_id` must update the index, so write latency and storage use can increase.
- **Creation lock and duration:** Creating the index can consume database resources and may block or delay other operations, depending on SQLite concurrency and database size.
- **Disk/storage impact:** The new B-tree consumes additional disk space.
- **Query-plan behavior:** SQLite may choose a scan for a low-selectivity value or after statistics change, so the actual plan and runtime metrics must be checked rather than assumed.
- **No automatic deployment:** The change should remain gated by human approval. `monitor.py`'s `approve` action provides the intended approval flow.

## Recovery verification

Use the following sequence after approved remediation:

1. Capture the before-plan again and confirm it remains `SCAN orders`.
2. Apply only the approved `CREATE INDEX IF NOT EXISTS` statement.
3. Capture the after-plan and confirm it contains `SEARCH orders USING INDEX idx_orders_customer_id`.
4. Generate 20 fresh lookup requests so the measurements are not the old recorded samples.
5. Re-run monitoring and compare the fresh metrics against the 25 ms threshold.
6. Recovery is supported when:
   - the query plan uses `idx_orders_customer_id`,
   - the fresh sample count is 20,
   - mean latency is materially below 25 ms, and
   - P95 latency is below 25 ms.
7. If the plan changes but latency remains elevated, inspect host CPU/I/O, SQLite locking, and the specific request workload before considering further changes.

## Evidence integrity

- Database inspection used SQLite URI mode `mode=ro`; it did not write to the database.
- No application code was modified.
- No database schema or data was modified.
- The investigation did not run `monitor.py approve`, did not create an index, and did not invoke an external AI API.
