"""Regression tests for defects identified by the VS Code Copilot review."""
import concurrent.futures
import http.client
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import app
import monitor
import agent_review


class ReviewRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.previous = (app.DATA, app.DB, app.METRICS, monitor.DB, monitor.DATA, monitor.REPORT)
        app.DATA = Path(self.tmp.name)
        app.DB = app.DATA / 'orders.db'
        app.METRICS = app.DATA / 'metrics.jsonl'
        monitor.DATA = app.DATA
        monitor.DB = app.DB
        monitor.REPORT = app.DATA / 'incident_report.json'
        app.initialize(200)

    def tearDown(self):
        (app.DATA, app.DB, app.METRICS, monitor.DB, monitor.DATA, monitor.REPORT) = self.previous
        self.tmp.cleanup()

    def _http(self, route):
        server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            try:
                connection.request('GET', route)
                response = connection.getresponse()
                return response.status, dict(response.getheaders()), response.read()
            finally:
                connection.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_encoded_digit_and_duplicate_ids_get_400(self):
        for path in ('/orders?customer_id=%C2%B2',
                     '/orders?customer_id=42&customer_id=43',
                     '/orders?customer_id=42&customer_id=',
                     '/orders?customer_id=',
                     '/orders?customer_id=' + '1'*10):
            status, headers, body = self._http(path)
            self.assertEqual(status, 400, path)
            self.assertIn('error', json.loads(body))

    def test_p95_nearest_rank_for_small_windows(self):
        for values, expected in [([1], 1), ([1, 99], 99),
                                 ([1,2,3,4,99], 99), (list(range(1,21)), 19)]:
            app.METRICS.write_text(''.join(json.dumps({'latency_ms': x})+'\n' for x in values), encoding='utf-8')
            m = app.latest_metrics()
            self.assertEqual(m['samples'], len(values))
            self.assertEqual(m['p95_ms'], expected)

    def test_malformed_metrics_rows_are_skipped(self):
        app.METRICS.write_text(''.join([json.dumps({'latency_ms':12})+'\n',
                                        'not json\n', '{}\n',
                                        json.dumps({'latency_ms': 'invalid'})+'\n',
                                        json.dumps({'latency_ms': float('nan')})+'\n',
                                        json.dumps({'latency_ms': -4})+'\n',
                                        json.dumps({'latency_ms': 7})+'\n']), encoding='utf-8')
        self.assertEqual(app.recent_latencies(), [12, 7])
        self.assertEqual(app.latest_metrics()['samples'], 2)

    def test_security_response_headers(self):
        status, headers, body = self._http('/')
        self.assertEqual(status, 200)
        self.assertTrue(headers['Content-Type'].startswith('text/html'))
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.assertIn(b'OpsPulse', body)

    def test_plan_does_not_create_missing_database(self):
        missing = app.DATA/'absent.db'
        with patch.object(monitor, 'DB', missing):
            with self.assertRaises(sqlite3.OperationalError):
                monitor.explain_query_plan()
        self.assertFalse(missing.exists())

    def test_concurrent_metrics_writes_form_valid_jsonl(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: app.lookup(42, 1), range(20)))
        self.assertEqual(len(results), 20)
        lines = app.METRICS.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 20)
        for line in lines:
            self.assertIn('latency_ms', json.loads(line))

    def test_approval_records_prechange_intent(self):
        monitor.diagnose({'samples':20,'mean_ms':60,'p95_ms':80,'threshold_ms':25})
        with patch('builtins.input', return_value='APPROVE'):
            monitor.approve()
        events = [json.loads(x) for x in (app.DATA/'approval_audit.jsonl').read_text().splitlines()]
        self.assertEqual([x['event'] for x in events], ['approval_intent','remediation_result'])
        self.assertEqual(events[-1]['outcome'], 'created')
        with patch('builtins.input', return_value='APPROVE'):
            monitor.approve()
        events = [json.loads(x) for x in (app.DATA/'approval_audit.jsonl').read_text().splitlines()]
        self.assertEqual(events[-1]['outcome'], 'already_present')

    def test_code_review_includes_dashboard_and_tests(self):
        self.assertIn('dashboard.html', agent_review.REVIEW_FILES)
        self.assertIn('tests/test_dashboard.py', agent_review.REVIEW_FILES)
        self.assertIn('tests/test_agent_contract.py', agent_review.REVIEW_FILES)
        self.assertNotIn('The database deliberately lacks', agent_review.PROMPT)

    def test_server_localhost_is_default(self):
        self.assertIn("os.getenv('AIOPS_HOST', '127.0.0.1')", Path(app.__file__).read_text())


if __name__ == '__main__':
    unittest.main()
