# AIDev agent provenance and review record

## Human assignment and authorization

The user requested completion of the AIDev-AIOps assignment and a submission-ready project package on December 14, 2026. Source code was prepared and reviewed in a ChatGPT conversation. The assistant identified a Windows SQLite connection cleanup issue from an actual PowerShell stack trace and prepared corrections and tests. The user requested completion of the project; no GitHub account action or classroom approval is claimed.

## Agent involved in preparation

- **Assistant:** ChatGPT, GPT-6 (current conversational model); no external MCP server or special runtime skill used for code changes.
- **Review scope:** database connection cleanup, input validation, query parameterization, test coverage, operator observability, explicit remediation approval.
- **Actions implemented:** closing SQLite connections, responsive dashboard, metrics and plan endpoints, incident reporting, an approval audit record, a separate optional AIDev code-review command, additional tests, and continuous integration workflow.
- **Verification:** 10 locally passing Python unittest cases and an isolated integration run, performed in Linux/Python 3.13.5 for the packaged evidence.
- **Human approval:** user authorized project completion; the application still requires explicit operator approval for live index changes. A separate actual AI coding-agent output via API/Copilot should be recorded for the live demo if the instructor requires it.

## Exact prompt used by integrated coding-review agent

See `agent_review.py` (`PROMPT` variable). The essential instruction is: review correctness, validation, SQL injection defense, Windows resource cleanup, safe concurrency, and missing tests. Never automatically edit or claim to have executed code; preserve the missing customer-ID index for the runtime incident; require human approval.

## Run a real agent interaction

After adding valid OpenAI API credentials to your shell:

```powershell
python -m pip install -r requirements-optional.txt
python agent_review.py
```

This creates `evidence/live_ai_code_review.json` with its timestamp, model, exact input prompt, and genuine response. **The packaged reference evidence does not include a fabricated model response.** To use GitHub Copilot as the development agent, paste the prompt from `docs/AI_CODING_PROMPTS.md` into the connected VS Code Copilot session and capture the actual response/screenshots.

## Boundary

The runtime incident is intentionally induced by a missing SQL index. It is not an accidental software defect discovered by the coding reviewer. The separation between development-stage improvements and operation-stage performance repair is central to the assignment.
