# OpsPulse live demonstration - 6 minutes

## Preflight (before class)

Run `python -m unittest discover -s tests -v` and `python demo_run.py`. Stop existing Python servers. Ensure this project's `data/` folder is absent or reset so the missing-index condition is reproducible. Do not delete other directories. Keep two VS Code terminals available.

## 0:00-0:50 - introduce the scenario

Say: "This is OpsPulse, an order-lookup web application. It tracks real query response times. We deliberately start with an inefficient database lookup to demonstrate the difference between development-stage AI assistance and AI for operations."

**Terminal 1:** `python app.py`  
**Browser:** `http://localhost:8000`  
Show the health status, the latency display, and the traffic generator.

## 0:50-1:50 - expose the bottleneck

**Terminal 2:**

```powershell
python monitor.py plan
python load_test.py --requests 20
python monitor.py check
```

Point out `SCAN orders`, `p95_ms > 25` and `ANOMALY`. Explain that latency exceeding a threshold identifies a symptom, not yet a proven cause. The SQL query plan provides independent support for the unindexed-lookup hypothesis.

## 1:50-2:40 - AI-capable investigation

With API credentials already configured, run:

```powershell
python monitor.py check --ai
```

Show the model-generated investigation only **if the call succeeds**. If it does not, say: "The telemetry and deterministic alert path work, but the authenticated model integration has not been verified in this run." Do not call the rule-based message an LLM response.

## 2:40-3:40 - manual approval

Run:

```powershell
python monitor.py approve
```

Show the SQL, read its consequence, type `APPROVE`, and display `SEARCH orders USING INDEX ...`. Explain that a recommendation is advisory and no write is permitted without a human action. The incident log records the approval.

## 3:40-4:45 - verify recovery

Run:

```powershell
python load_test.py --requests 20
python monitor.py check
python monitor.py plan
```

Return to the dashboard and show NORMAL and lower measured latency. Explain that the improvement is workload-dependent and that the synthetic benchmark repeats the same query twelve times per request to make differences easy to measure.

## 4:45-5:45 - development-stage review and architecture

Say: "The development stage covers source review, input safety, Windows database handle cleanup, testing, and a separate AI code-review workflow. The operational stage starts only when the deployed service produces measurable signals."

Show `docs/AI_CODING_REVIEW.md` and, **only if actually generated**, `evidence/live_ai_code_review.json`. Explain the explicit difference between a conversational AI-assisted build and a separately authenticated agent call.

## 5:45-6:00 - close

Say: "The experiment demonstrates monitoring, investigation, a gated repair, and objective verification. It is a local proof of concept, not a multi-region or AWS production deployment."

## Backup

If the live server fails, run `python demo_run.py` and open `evidence/local_demo_results.json`; this is a *recorded, local, deterministic integration experiment*, not a substitute for a successful live LLM call or the required live demo. Carry the report PDF as a backup.
