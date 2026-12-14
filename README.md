# OpsPulse | AIDev–AIOps Database Reliability Project

**An end-to-end demonstration of AI-assisted software development, runtime anomaly detection, human-approved remediation, and measured recovery.**

![Latest measured performance](evidence/latency_comparison.png)

## What is in this repository?

- **Customer-order application:** a Python HTTP server with 100,000 generated SQLite order records, search endpoint, health check, and a live, responsive dashboard (`app.py`, `dashboard.html`).
- **Instrumentation:** request latencies written to JSONL and displayed as rolling mean/p95 and a recent-history chart.
- **AIOps workflow:** a real operational signal, alert rule, investigation, query-plan evidence, a recommended index, and a **human approval gate** (`monitor.py`).
- **Optional live LLM connection:** an OpenAI Responses API integration for the *operational* analysis (`monitor.py check --ai`) and a separate development-stage AI coding-review agent (`agent_review.py`). A valid API key is required for either live model call.
- **Verified evidence:** isolated before/after integration run with query plans and timing measurements (`demo_run.py`, `evidence/local_demo_results.json`). This specific evidence is **rule-based**, not from a live LLM.
- **Quality:** 19 automated unit tests, GitHub Actions test workflow for Windows and Linux, and optional Docker Compose deployment. The Windows SQLite test cleanup has been corrected in `tests/test_dashboard.py`.
- **Submission materials:** a final report, proposal, live demo script, architecture/config notes, and instructor handoff checklist in `docs/`.

## Copilot code review and operational investigation

The course demonstration also includes separate **VS Code Copilot** analysis saved by the operator as
`evidence/copilot_investigation.md` and `evidence/copilot_code_review.md`.
These are genuine Copilot-assisted manual investigations; they are **not** proof that the
`monitor.py check --ai` in-process OpenAI integration succeeded. That API request was blocked
by unavailable credits on the user's account. Preserve the Copilot evidence and accurately
report its model as *unavailable from Copilot runtime* when that is what Copilot reports.

A post-review security and reliability patch corrected input validation, nearest-rank P95,
metrics parsing and synchronized writing, local-only network binding, the read-only SQLite
plan command, and approval auditing. See `docs/CODE_REVIEW_REMEDIATION.md`.

**Existing demo evidence is preserved.** Do not delete `data/` or `evidence/` while applying
this patch. An index already exists after the approved repair, so a later `plan` should show
`SEARCH orders USING INDEX` and the monitor may report NORMAL.

## Quick start - Windows PowerShell

1. Extract the project ZIP and open the `AIDev_AIOps_Project` directory in VS Code.
2. In a new VS Code terminal, run:

```powershell
python -m unittest discover -s tests -v
python demo_run.py
python app.py
```

3. Open **http://localhost:8000**. The dashboard is live. You can select **Generate 20 requests** to create traffic.
4. Open a *second* VS Code terminal in the same folder:

```powershell
python monitor.py plan
python monitor.py check
```

On a fresh database (not an already repaired one) the initial query plan should include `SCAN orders`, and a run of 20 slow requests should produce `ANOMALY`.

5. To demonstrate manual approval:

```powershell
python monitor.py approve
```

Review the SQL and type **APPROVE**. No fix is applied unless this exact confirmation is entered. Then generate another 20 requests and run:

```powershell
python monitor.py plan
python monitor.py check
```

Now the query plan should include `SEARCH orders USING INDEX idx_orders_customer_id`, and the alert should return to NORMAL.

> If previous experiments already created the index, stop the server and delete **only this project’s generated `data/` directory**. Start `python app.py` again to initialize a fresh demonstration. Your repository files will not be deleted.

## Real AI-agent calls

The following commands connect to a **real model**. They require an OpenAI API key with API access; a ChatGPT subscription alone does not supply a key. Do not commit keys, paste them into project files, or show them during the demo.

```powershell
python -m pip install -r requirements-optional.txt
$env:OPENAI_API_KEY="YOUR_PRIVATE_API_KEY"
$env:OPENAI_MODEL="gpt-4.1-mini"
```

After your traffic has produced an anomaly, ask the *operational* agent to analyze the measured data:

```powershell
python monitor.py check --ai
```

To request a *development-stage* code review and record its actual prompt/output in the evidence directory:

```powershell
python agent_review.py
```

Both commands use advisory AI: the model cannot alter your code or database by itself. The human change gate is separate.

**If model calls have not been run, describe them as implemented but unverified in your submitted report.** The saved local experiment does not prove live OpenAI connectivity.

## Reproduce the supplied benchmark

```powershell
python demo_run.py
```

This script creates a new temporary database and ephemeral web server, takes 20 samples, flags an incident, applies the known SQL fix in a *test-only scripted environment*, and takes another 20 samples. It saves the resulting JSON under `evidence/local_demo_results.json`.

The automation is deliberately different from the **live classroom approval workflow**, which requires you to type `APPROVE`. Measurements vary by hardware, Python/SQLite versions, and running processes. No external cloud or user data is involved.

## Docker deployment (optional)

```powershell
docker compose up --build -d
```

Open `http://localhost:8000`. The container exposes the site only on the host loopback address. Local state is shared with the host through `./data`. To stop the deployment, run `docker compose down`.

This is a **local container deployment**, not a public AWS hosting claim. Confirm any hosting expectation with the instructor.

## Routes

| Route | Function |
|---|---|
| `/` or `/dashboard` | Operator dashboard with traffic generator and status |
| `/health` | Health response |
| `/orders?customer_id=42` | Parameterized order lookup with latency measurement |
| `/metrics` | Last 20 lookup samples, mean/p95 and threshold |
| `/recent` | Last 20 individual latency measurements |
| `/plan` | Read-only SQLite query-plan output |
| `/incident` | Last monitor status; no approval endpoint is exposed |

## Verified environment

The packaged `evidence/local_demo_results.json` records the reference execution on 2026-12-14 using Python 3.13.5 and SQLite 3.46.1 on Linux. The runner re-collects evidence on the computer on which it is executed. The Windows/Python 3.14 environment should be checked using the same test command; the prior database-handle cleanup error has been addressed in this package.

## Instructor deliverables

- [Final report](docs/FINAL_REPORT.md) and its PDF rendering (`Final_Report.pdf`)
- [Project proposal](docs/PROPOSAL.md) and PDF (`Project_Proposal.pdf`)
- [Demo script](docs/DEMO_SCRIPT.md)
- [Configuration and version inventory](docs/CONFIGURATION.md)
- [Prompt + review record](docs/AI_CODING_REVIEW.md)
- [Submission/handoff checklist](docs/SUBMISSION_CHECKLIST.md)

### Scope and provenance

This educational demonstration uses fabricated order data only. It does not implement AWS RDS, auto scaling, or high availability, and its deterministic anomaly rule must **not** be described as an LLM. Human review and an authenticated live model call should be completed and truthfully recorded before claiming both active AI-agent stages in the live demonstration.
