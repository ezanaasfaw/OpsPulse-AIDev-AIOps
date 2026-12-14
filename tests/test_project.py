import os
import tempfile
import unittest
from pathlib import Path

class AppTests(unittest.TestCase):
    def test_database_and_lookup(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ['AIOPS_DATA_DIR'] = d
            import app
            old_data, old_db, old_metrics = app.DATA, app.DB, app.METRICS
            try:
                app.DATA, app.DB, app.METRICS = Path(d), Path(d)/'orders.db', Path(d)/'metrics.jsonl'
                app.initialize(1000)
                rows, latency = app.lookup(42, 2)
                self.assertEqual(len(rows), 1)
                self.assertGreaterEqual(latency, 0)
                self.assertEqual(app.latest_metrics()['samples'], 1)
            finally:
                app.DATA, app.DB, app.METRICS = old_data, old_db, old_metrics

    def test_anomaly_detection(self):
        import monitor
        m = {'samples': 20, 'mean_ms': 60, 'p95_ms': 90, 'threshold_ms': 25}
        old_data, old_report = monitor.DATA, monitor.REPORT
        with tempfile.TemporaryDirectory() as d:
            try:
                monitor.DATA, monitor.REPORT = Path(d), Path(d)/'incident_report.json'
                self.assertEqual(monitor.diagnose(m)['status'], 'ANOMALY')
                self.assertEqual(monitor.diagnose({**m, 'p95_ms': 1})['status'], 'NORMAL')
            finally:
                monitor.DATA, monitor.REPORT = old_data, old_report

if __name__ == '__main__':
    unittest.main()
