# Final instructor handoff - what is verified and what needs the owner

## Verified in this package

- [x] Runnable order-lookup web service and operator dashboard.
- [x] Reproducible operational slowdown, latency tracking, and detection.
- [x] SQL query-plan evidence before/after optimization.
- [x] Human approval gate preventing unauthorized database changes.
- [x] 10 automated tests passing locally in the reference environment.
- [x] Reproducible integration demo and preserved JSON result.
- [x] Separate, configurable AI coding-review command and AIOps model call.
- [x] Technical report, proposal, architecture/agent inventory, prompt record, citations, and scripted live demo.
- [x] Docker configuration and GitHub Actions CI configuration included.

## Account-specific completion steps - cannot be certified by the package

- [ ] Open the project on your Windows computer and rerun the 10 tests and the demo; capture evidence or logs. The packaged reference test was on Linux.
- [ ] Create/push a GitHub repository and insert the real URL in the report. No repository URL has been invented.
- [ ] If the AIOps LLM integration is required for your demonstration, set a real API key, run `python monitor.py check --ai`, and save its output.
- [ ] Run a real coding-agent review using Copilot or `python agent_review.py`, inspect recommendations, and record the output and any human decision.
- [ ] Run the live classroom demonstration, including `python monitor.py approve` with manual confirmation.
- [ ] Confirm whether the instructor accepts local/Docker deployment or requires a public cloud deployment. The assignment PDF describes deployment but does not explicitly mandate AWS hosting.

## Create the GitHub repository

From this project folder in VS Code PowerShell:

```powershell
git init
git add .
git commit -m "Complete OpsPulse AIDev AIOps reliability demonstration"
git branch -M main
```

Create a new empty GitHub repo named `OpsPulse-AIDev-AIOps`, then replace the URL with your own:

```powershell
git remote add origin https://github.com/YOUR_USERNAME/OpsPulse-AIDev-AIOps.git
git push -u origin main
```

The final report includes a labeled repository field that should be replaced once the actual URL exists. Do not use a placeholder as if it is a real link.

## What to submit to Canvas

Submit `Final_Report.pdf` and/or `Final_Report.md` as required by Canvas, plus the genuine GitHub repository URL. If Canvas supports attachments, you can include `Project_Proposal.pdf` and `evidence/local_demo_results.json`. Be ready to run the scripted live demo in class. Do not upload `.env` files or API keys.
