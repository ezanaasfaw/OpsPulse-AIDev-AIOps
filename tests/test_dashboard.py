"""Smoke tests for operator-facing endpoints and query-plan transition."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import monitor


class DashboardAndRemediationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original = (app.DATA, app.DB, app.METRICS, monitor.DB, monitor.DATA, monitor.REPORT)
        app.DATA = Path(self.tmp.name)
        app.DB = app.DATA / 'orders.db'
        app.METRICS = app.DATA / 'metrics.jsonl'
        monitor.DATA = app.DATA
        monitor.DB = app.DB
        monitor.REPORT = app.DATA / 'incident_report.json'
        app.initialize(1000)

    def tearDown(self):
        app.DATA, app.DB, app.METRICS, monitor.DB, monitor.DATA, monitor.REPORT = self.original
        self.tmp.cleanup()

    def test_query_plan_transitions_from_scan_to_search(self):
        self.assertIn('SCAN orders', str(monitor.explain_query_plan()))
        # app.database() commits and explicitly closes the SQLite connection.
        # sqlite3.connect() used directly as a context manager does NOT close
        # the connection on exit, which locks TemporaryDirectory on Windows.
        with app.database() as con:
            con.execute(monitor.INDEX_SQL)
        self.assertIn('SEARCH orders USING INDEX', str(monitor.explain_query_plan()))

    def test_approval_is_not_automatic(self):
        bad = {'samples': 20, 'mean_ms': 62, 'p95_ms': 78, 'threshold_ms':25}
        monitor.diagnose(bad)
        with patch('builtins.input', return_value='NO'):
            monitor.approve()
        self.assertIn('SCAN orders', str(monitor.explain_query_plan()))
        with patch('builtins.input', return_value='APPROVE'):
            monitor.approve()
        self.assertIn('SEARCH orders USING INDEX', str(monitor.explain_query_plan()))
        incident = json.loads(monitor.REPORT.read_text(encoding='utf-8'))
        self.assertEqual(incident['approval']['approval_method'], 'operator typed APPROVE')

    def test_html_dashboard_exists(self):
        self.assertIn(b'OpsPulse', app.DASHBOARD.read_bytes())
        self.assertIn(b'Generate 20 requests', app.DASHBOARD.read_bytes())

if __name__ == '__main__':
    unittest.main()
