import http.client
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
import app


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (app.DATA, app.DB, app.METRICS)
        app.DATA = Path(self.tmp.name)
        app.DB = app.DATA / 'orders.db'
        app.METRICS = app.DATA / 'metrics.jsonl'
        app.initialize(200)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        app.DATA, app.DB, app.METRICS = self.saved
        self.tmp.cleanup()

    def request(self, route):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            conn.request('GET', route)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_invalid_customer_rejected(self):
        for route in ['/orders?customer_id=hello', '/orders?customer_id=-1',
                      '/orders?customer_id=10000', '/orders?customer_id=1%20OR%201=1']:
            status, body = self.request(route)
            self.assertEqual(status, 400)
            self.assertIn('error', body)

    def test_metrics_after_valid_request(self):
        status, body = self.request('/orders?customer_id=42')
        self.assertEqual(status, 200)
        self.assertIn('orders', body)
        status, metrics = self.request('/metrics')
        self.assertEqual(status, 200)
        self.assertEqual(metrics['samples'], 1)
        self.assertGreaterEqual(metrics['p95_ms'], 0)

    def test_missing_route(self):
        status, body = self.request('/unknown')
        self.assertEqual(status, 404)
