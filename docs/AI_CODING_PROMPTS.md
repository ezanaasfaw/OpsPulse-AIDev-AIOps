# Copy/paste prompts for a real AI coding agent

**Agent/tool:** VS Code Copilot Chat or `python agent_review.py` (OpenAI Responses API).  
**Source files:** `app.py`, `monitor.py`, `tests/test_http.py`, `tests/test_project.py`, `tests/test_dashboard.py`.  
**Human role:** read proposals, decide which to accept, and run tests after changes.

## Prompt 1 - code review

> Review this Python order-lookup web service for code correctness, SQL injection protection, input validation, database connection cleanup on Windows, concurrency risks, and tests. Identify the top three actionable issues with source filenames and explain the recommended changes. Do not apply any change automatically. Do **not** create an index on `orders.customer_id`; that is reserved for our later runtime-operations demonstration. Wait for my approval.

## Prompt 2 - validation and tests

> Based on the current code, propose two tests that cover input validation and a human-approval remediation gate. Explain what each proves, then wait for human approval before editing. Do not claim a test passed unless you executed it.

## Prompt 3 - final technical review

> Review the final project against these requirements: development-stage AI coding review, web application deployment, runtime anomaly monitoring, model-generated AIOps investigation, human-approved remediation, verification, and documentation. Categorize each criterion as demonstrated, implemented but unverified, or missing. Do not treat rule-based monitoring as a language-model response.

**Evidence rule:** Record the exact tool, model, prompt, response, human decision, actual edits, test results, and commit ID. Never invent a run or an approval.
