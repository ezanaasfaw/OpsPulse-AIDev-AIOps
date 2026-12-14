"""Operational monitor and human-gated database optimization for OpsPulse.

Monitoring is rule-based unless --ai succeeds. All changes require the operator
to type APPROVE. An append-only local audit ledger records intent before DDL.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
import sqlite3
import urllib.request
from pathlib import Path

from app import DB, DATA

ROOT = Path(__file__).resolve().parent
REPORT = DATA / 'incident_report.json'
AUDIT = DATA / 'approval_audit.jsonl'
INDEX_NAME = 'idx_orders_customer_id'
INDEX_SQL = 'CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id)'


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def _write_json_atomic(path, value):
    """Replace a JSON report atomically (within a single filesystem)."""
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent,
                                         prefix='.incident-', suffix='.tmp', delete=False) as f:
            name = Path(f.name)
            json.dump(value, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        name.replace(path)
    finally:
        if name is not None and name.exists():
            name.unlink()


def _audit(event):
    """Persist a human-approval event before or after a DB change."""
    audit_path = REPORT.parent / 'approval_audit.jsonl'
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_path.open('a', encoding='utf-8') as f:
        f.write(json.dumps(event) + '\n')
        f.flush()
        os.fsync(f.fileno())


def metrics(url):
    with urllib.request.urlopen(url.rstrip('/') + '/metrics', timeout=10) as response:
        return json.load(response)


def explain_query_plan():
    # URI read-only mode prevents a diagnostic command from creating a new DB.
    uri = Path(DB).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True, timeout=15)) as con:
        return [tuple(x) for x in con.execute('EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id=?', (42,))]


def _index_present():
    uri = Path(DB).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True, timeout=15)) as con:
        return con.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name=?", (INDEX_NAME,)).fetchone() is not None


def diagnose(m, use_ai=False):
    slow = m['samples'] >= 5 and m['p95_ms'] > m['threshold_ms']
    incident = {'recorded_at': utc_now(), 'metrics': m,
                'status': 'ANOMALY' if slow else 'NORMAL',
                'evidence': f"p95={m['p95_ms']} ms; threshold={m['threshold_ms']} ms; samples={m['samples']}",
                'suspected_cause': 'Missing index on orders.customer_id (hypothesis; verify query plan).' if slow else 'No alert threshold exceeded.',
                'suggested_fix': INDEX_SQL if slow else None,
                'approval_required': True,
                'analysis_mode': 'rule-based (not an AI model)'}
    if use_ai and slow:
        key = os.getenv('OPENAI_API_KEY')
        if not key:
            raise RuntimeError('Set OPENAI_API_KEY to use --ai. Otherwise, omit --ai for the rule-based monitor.')
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError('Install the optional SDK: python -m pip install -r requirements-optional.txt') from exc
        try:
            observed_plan = explain_query_plan()
        except (sqlite3.Error, OSError) as exc:
            observed_plan = f'Could not inspect current database: {type(exc).__name__}'
        response = OpenAI(api_key=key).responses.create(
            model=os.getenv('OPENAI_MODEL', 'gpt-4.1-mini'),
            instructions=('You are a cautious AIOps incident analyst. Distinguish historical metrics from '
                          'the CURRENT query plan. Explain evidence, plausible causes and risks. '
                          'Never claim that you ran commands or changed the database. '
                          'Do not propose an index unless the current plan justifies it. '
                          'Changes require separate human approval.'),
            input=json.dumps({'metrics': m,
                              'schema': 'orders(id primary key, customer_id int, product text, amount real)',
                              'query': 'SELECT * FROM orders WHERE customer_id=?',
                              'current_query_plan': observed_plan,
                              'caution': 'An earlier anomaly may already have been remediated; do not assume the index is missing.'}))
        incident['ai_analysis'] = response.output_text
        incident['analysis_mode'] = 'OpenAI Responses API'
        incident['model'] = os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')
    _write_json_atomic(REPORT, incident)
    return incident


def approve():
    if not REPORT.exists():
        raise RuntimeError('No investigation found; run: python monitor.py check')
    incident = json.loads(REPORT.read_text(encoding='utf-8'))
    if incident['status'] != 'ANOMALY':
        raise RuntimeError('Latest report does not show an anomaly; no change needed.')
    before_plan = explain_query_plan()
    before_index = _index_present()
    print('Planned SQL:', INDEX_SQL)
    print('Query plan BEFORE:', before_plan)
    print('Index already present:', before_index)
    confirmation = input('Human approval: type APPROVE to apply this index: ')
    if confirmation != 'APPROVE':
        print('Not approved; no changes made.')
        return
    stamp = utc_now()
    # Log intent before mutating SQLite. If a later write fails, the approved
    # intent still exists even if final report.json cannot be updated.
    intent = {'event': 'approval_intent', 'recorded_at_utc': stamp,
              'approval_method': 'operator typed APPROVE', 'approved_sql': INDEX_SQL,
              'before_query_plan': before_plan, 'index_existed_before': before_index}
    _audit(intent)
    try:
        with closing(sqlite3.connect(DB, timeout=15)) as con:
            con.execute(INDEX_SQL)
            con.commit()
        after_plan = explain_query_plan()
        status = 'already_present' if before_index else 'created'
        _audit({'event': 'remediation_result', 'recorded_at_utc': utc_now(),
                'approved_at_utc': stamp, 'outcome': status,
                'after_query_plan': after_plan})
    except Exception as exc:
        # Database change could have succeeded even if a later step failed;
        # preserve intent and surface uncertainty rather than claiming success.
        try:
            _audit({'event': 'remediation_error', 'recorded_at_utc': utc_now(),
                    'approved_at_utc': stamp, 'error_type': type(exc).__name__})
        finally:
            raise
    print('Query plan AFTER:', after_plan)
    incident['approval'] = {'approved_at_utc': stamp,
                            'approval_method': 'operator typed APPROVE',
                            'approved_sql': INDEX_SQL, 'outcome': status,
                            'before_query_plan': before_plan, 'after_query_plan': after_plan}
    _write_json_atomic(REPORT, incident)
    print('Index status:', status, '; approval audit saved in approval_audit.jsonl.')
    print('Generate 20 fresh requests and run monitoring again to measure improvement.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['check', 'approve', 'plan'])
    parser.add_argument('--url', default='http://127.0.0.1:8000')
    parser.add_argument('--ai', action='store_true', help='Use real LLM analysis (API key and openai package required)')
    args = parser.parse_args()
    if args.action == 'check':
        print(json.dumps(diagnose(metrics(args.url), use_ai=args.ai), indent=2))
    elif args.action == 'approve':
        approve()
    else:
        print(explain_query_plan())
