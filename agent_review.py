"""Development-time coding agent (OpenAI Responses API); advisory only.

This program NEVER patches, commits, or deploys source code. It writes a review
for a human to inspect. Configure OPENAI_API_KEY and install openai to run it.
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROMPT = (
    "You are a software code-review agent. Review the provided Python HTTP/SQLite "
    "service for correctness, input validation, SQL injection defense, resource "
    "cleanup on Windows, safe concurrency, and missing tests. Return prioritized "
    "findings, locations, proposed edits, and reasoning. Never claim to have "
    "executed or edited code. The historical demo begins without an index, but "
    "the live database may already have been repaired; never assume its current state. "
    "A human must approve all proposed code modifications."
)


REVIEW_FILES = ['app.py', 'monitor.py', 'agent_review.py', 'dashboard.html',
                'tests/test_project.py', 'tests/test_http.py', 'tests/test_dashboard.py',
                'tests/test_agent_contract.py', 'tests/test_review_regressions.py']

def run_review():
    key = os.getenv('OPENAI_API_KEY')
    if not key:
        raise RuntimeError('OPENAI_API_KEY must be configured for a genuine model-generated review.')
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError('Run: python -m pip install -r requirements-optional.txt') from exc
    files = REVIEW_FILES
    payload = [{'file': f, 'content': (ROOT/f).read_text(encoding='utf-8')} for f in files]
    model = os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')
    result = OpenAI(api_key=key).responses.create(
        model=model, instructions=PROMPT,
        input=json.dumps({'project': 'OpsPulse AIDev-AIOps', 'files': payload}),
    )
    artifact = {
        'recorded_at_utc': datetime.now(timezone.utc).isoformat(),
        'agent': 'AI Coding Review Agent', 'provider': 'OpenAI Responses API',
        'model': model, 'prompt': PROMPT, 'files': files,
        'response': result.output_text,
        'human_approval': 'PENDING - advisory output, no edits automatically applied',
    }
    out = ROOT/'evidence'/'live_ai_code_review.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(artifact, indent=2), encoding='utf-8')
    print(f'Model review recorded: {out}')
    print(result.output_text)


if __name__ == '__main__':
    argparse.ArgumentParser(description='Run genuine AI code review with explicit credentials').parse_args()
    run_review()
