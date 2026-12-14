# Code Review Remediation Record — OpsPulse

**Source of findings:** VS Code Copilot review dated December 14, 2026, saved locally as `evidence/copilot_code_review.md`. The Copilot runtime did not expose a model identifier. Its review is *AI-assisted human-in-the-loop code review*, not an authenticated runtime OpenAI API call.

**Patch scope:** The human operator applies these changes after inspecting Copilot's review. The historical anomaly/recovery experiment (20 requests, before 99.318 ms, after 3.339 ms on the operator's computer) remains unchanged and is not rerun/reset by the patch.

## Changes made (proposed for user to apply)

| Review finding | Resolution |
|---|---|
| Non-ASCII customer ID crashes server | Reject every input except exactly one 1–4-character ASCII decimal ID in 0–9999; HTTP 400. |
| P95 incorrect at 2 and 5 samples | Explicit nearest-rank `ceil(0.95*n)-1`, including n=1,2,5,20. |
| Network exposure | Bind local Python service to `127.0.0.1` by default. Docker opts into `0.0.0.0` internally; Compose publishes host port only on localhost. |
| Duplicate IDs accepted | Reject duplicates and blank IDs. |
| Malformed metrics crash endpoint | Skip malformed JSON, missing/invalid fields, negative and non-finite latencies. |
| Post-commit audit divergence | Record append-only approval intent before SQL; record outcome after SQL. Atomically replace incident JSON. Report `created` vs `already_present`. No cross-resource transaction is claimed. |
| Code agent misses surfaces | Add dashboard, self-review source, and all test files to optional code-agent input. |
| Agent prompts assume index missing | Remove stale assumption and include a current, read-only query plan in live diagnostic input. |
| Plan diagnostic can create DB | Connect in read-only mode. |
| Untrusted incident fields injected as HTML | Render server-provided incident text with `textContent`. |
| Missing response security header | Set explicit content types and `X-Content-Type-Options: nosniff`. |
| Unsynchronized writes | Lock metrics JSONL file access in this single Python process. |
| Schema not checked | Verify key column types of existing `orders` table at initialization. |

## Verification

The updated source ran **19 of 19 tests successfully** on the patch-development Linux environment, including nine new regressions in `tests/test_review_regressions.py`. The isolated `demo_run.py` benchmark still transitioned **ANOMALY → NORMAL** after indexing. These checks do **not** establish that the patched files have been successfully applied and run on the Windows operator's machine; the operator must rerun the tests there.

## Accepted limitations

- The service is a *local educational demo*, not a production service. No authentication, RBAC, rate limiting across processes, full threat model, or fault-tolerant persistent metrics pipeline is provided.
- A JSONL audit ledger and SQLite cannot be updated within a single atomic transaction. An approval intent written before the DDL is retained even if subsequent report updates fail. Operator review is still needed in failure recovery.
- The demo's 12 repeated SQL lookups intentionally amplify the historical indexing problem. Do not expose this service to the public internet.
- The in-process OpenAI API integration was blocked by unavailable API credits. The Copilot analysis files are separate AI-assisted evidence. No successful live OpenAI call is claimed.
- The current index is intentionally **not removed** and the user’s existing `data/` and `evidence/` folders must be preserved.

## Rerun commands on Windows

```powershell
python -m unittest discover -s tests -v
python monitor.py plan
python monitor.py check
```

Verify the new test total is 19 and the latest plan shows `SEARCH orders USING INDEX ...` on the already-repaired local database. For a new isolated before/after run (does not change the live local DB), use `python demo_run.py`; this **overwrites only the `evidence/local_demo_results.json` reference run**, so preserve the previous run first if needed.
