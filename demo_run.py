"""Reproduce end-to-end test and export timestamped evidence; no external AI calls.

This script intentionally creates a temporary isolated database and applies the
same SQL fix only after a scripted approval *for the automated test*, not the
interactive classroom workflow. The actual live demo uses monitor.py approve.
"""
import json
import math
from contextlib import closing
import os
import platform
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / 'evidence'


def get(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def percentile95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def sample(base, n=20):
    vals = [get(f'{base}/orders?customer_id={100+i%50}')['query_latency_ms'] for i in range(n)]
    return {'n': len(vals), 'mean_ms': round(statistics.mean(vals), 3), 'p95_ms': percentile95(vals),
            'min_ms': min(vals), 'max_ms': max(vals), 'raw_ms': vals}


def query_plan(db):
    with closing(sqlite3.connect(db)) as conn:
        return [list(row) for row in conn.execute(
            'EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id=?', (42,))]


def main():
    EVIDENCE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aiops_demo_') as d:
        env = os.environ.copy()
        env['AIOPS_DATA_DIR'] = d
        # Reserve an OS-assigned available port. There remains a small race until binding.
        import socket
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        env['PORT'] = str(port)
        base = f'http://127.0.0.1:{port}'
        with open(os.devnull, 'w') as devnull:
            server = subprocess.Popen([sys.executable, str(ROOT/'app.py')], env=env, stdout=devnull, stderr=devnull)
            try:
                for _ in range(120):
                    if server.poll() is not None:
                        raise RuntimeError('Web app exited unexpectedly')
                    try:
                        if get(base+'/health').get('status') == 'ok':
                            break
                    except Exception:
                        time.sleep(.1)
                else:
                    raise RuntimeError('Web application did not start')
                import monitor
                db = Path(d)/'orders.db'
                before_plan = query_plan(db)
                before = sample(base)
                first_metrics = get(base+'/metrics')
                # diagnose is the same rule-based path as monitor.py check, but use
                # the isolated data location so no user's local project is touched.
                old_data, old_report = monitor.DATA, monitor.REPORT
                try:
                    monitor.DATA, monitor.REPORT = Path(d), Path(d)/'incident_report.json'
                    first_incident = monitor.diagnose(first_metrics)
                finally:
                    monitor.DATA, monitor.REPORT = old_data, old_report
                if first_incident['status'] != 'ANOMALY':
                    raise RuntimeError(f'Demo did not trigger alert: {first_metrics}')
                with closing(sqlite3.connect(db)) as con:
                    con.execute(monitor.INDEX_SQL)
                    con.commit()
                after_plan = query_plan(db)
                after = sample(base)
                final_metrics = get(base+'/metrics')
                try:
                    monitor.DATA, monitor.REPORT = Path(d), Path(d)/'incident_report.json'
                    final_incident = monitor.diagnose(final_metrics)
                finally:
                    monitor.DATA, monitor.REPORT = old_data, old_report
                report = {
                    'timestamp_utc': datetime.now(timezone.utc).isoformat(),
                    'environment': {'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version,
                                    'platform': platform.platform()},
                    'test_kind': 'automated, isolated local integration run; no live LLM used',
                    'requests_each': 20,
                    'before': {'benchmark': before, 'query_plan': before_plan,
                               'metrics': first_metrics, 'incident': first_incident},
                    'after': {'benchmark': after, 'query_plan': after_plan,
                              'metrics': final_metrics, 'incident': final_incident},
                    'mean_speedup': round(before['mean_ms'] / after['mean_ms'], 2) if after['mean_ms'] else None,
                    'mean_reduction_percent': round((1-after['mean_ms']/before['mean_ms'])*100,2) if before['mean_ms'] else None,
                }
                outfile = EVIDENCE/'local_demo_results.json'
                outfile.write_text(json.dumps(report, indent=2), encoding='utf-8')
                print(json.dumps({'before_mean_ms': before['mean_ms'], 'after_mean_ms': after['mean_ms'],
                                  'before_alert': first_incident['status'], 'after_alert': final_incident['status'],
                                  'before_plan': before_plan, 'after_plan': after_plan,
                                  'result_file': str(outfile)}, indent=2))
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()

if __name__ == '__main__':
    main()
