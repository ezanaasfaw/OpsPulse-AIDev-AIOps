"""OpsPulse local order-lookup demo, performance telemetry, and dashboard.

Synthetic demo only. Listening on loopback by default is deliberate: this app has
no authentication and its traffic generator repeats database queries.
"""
from contextlib import contextmanager
import json
import math
import os
import re
import sqlite3
import statistics
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DASHBOARD = ROOT / 'dashboard.html'
DATA = Path(os.getenv('AIOPS_DATA_DIR', str(ROOT / 'data')))
DB = DATA / 'orders.db'
METRICS = DATA / 'metrics.jsonl'
METRICS_LOCK = threading.Lock()
CUSTOMER_ID_PATTERN = re.compile(r'[0-9]+\Z')


@contextmanager
def database():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=15)
    try:
        with con:
            yield con
    finally:
        con.close()  # Windows file handles must be explicitly released.


def initialize(rows=100000):
    with database() as con:
        con.execute('CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL, product TEXT NOT NULL, amount REAL NOT NULL)')
        schema = {row[1]: row[2].upper() for row in con.execute('PRAGMA table_info(orders)')}
        expected = {'id': 'INTEGER', 'customer_id': 'INTEGER', 'product': 'TEXT', 'amount': 'REAL'}
        if not all(schema.get(name) == kind for name, kind in expected.items()):
            raise RuntimeError('Existing orders table has an incompatible schema; no data changed.')
        count = con.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
        if count == 0:
            con.executemany('INSERT INTO orders(customer_id,product,amount) VALUES(?,?,?)',
                            ((i % 10000, f'product-{i % 30}', round((i % 500) * 1.23, 2)) for i in range(rows)))


def lookup(customer_id, repetitions=12):
    # 12 repeats make the known missing-index demonstration observable.
    start = time.perf_counter()
    with database() as con:
        result = []
        for _ in range(repetitions):
            result = con.execute('SELECT id,customer_id,product,amount FROM orders WHERE customer_id=?', (customer_id,)).fetchall()
    latency_ms = (time.perf_counter() - start) * 1000
    event = {'timestamp': time.time(), 'customer_id': customer_id,
             'latency_ms': round(latency_ms, 3), 'count': len(result)}
    DATA.mkdir(parents=True, exist_ok=True)
    with METRICS_LOCK:
        with METRICS.open('a', encoding='utf-8') as f:
            f.write(json.dumps(event) + '\n')
    return [{'id': a, 'customer_id': b, 'product': c, 'amount': d} for a,b,c,d in result], latency_ms


def recent_latencies(limit=20):
    """Return at most `limit` valid recent samples, ignoring malformed records."""
    if not METRICS.exists():
        return []
    with METRICS_LOCK:
        raw_lines = METRICS.read_text(encoding='utf-8').splitlines()
    values = []
    for line in reversed(raw_lines):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
            latency = event['latency_ms']
            if isinstance(latency, bool) or not isinstance(latency, (int, float)):
                continue
            latency = float(latency)
            if not math.isfinite(latency) or latency < 0:
                continue
        except (ValueError, TypeError, KeyError):
            continue
        values.append(latency)
        if len(values) == limit:
            break
    return list(reversed(values))


def latest_metrics(limit=20):
    nums = recent_latencies(limit)
    if not nums:
        return {'samples': 0, 'mean_ms': 0, 'p95_ms': 0, 'threshold_ms': 25}
    vals = sorted(nums)
    # Nearest-rank P95: ceil(0.95*n)-1, including for n=1,2,5.
    p95 = vals[math.ceil(.95 * len(vals)) - 1]
    return {'samples': len(nums), 'mean_ms': round(statistics.mean(nums), 3),
            'p95_ms': round(p95, 3), 'threshold_ms': 25}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        body = json.dumps(payload, indent=2).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlparse(self.path)
        if route.path in ('/', '/dashboard'):
            body = DASHBOARD.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if route.path == '/recent':
            return self.reply(200, {'latencies_ms': recent_latencies()})
        if route.path == '/incident':
            report = DATA / 'incident_report.json'
            if not report.exists():
                return self.reply(200, {'status': 'NOT_CHECKED'})
            try:
                incident = json.loads(report.read_text(encoding='utf-8'))
                return self.reply(200, {k: incident.get(k) for k in ('status','evidence','suspected_cause','analysis_mode','recorded_at')})
            except (ValueError, TypeError):
                return self.reply(500, {'error': 'Incident report could not be read'})
        if route.path == '/plan':
            with database() as con:
                plan = [list(r) for r in con.execute('EXPLAIN QUERY PLAN SELECT * FROM orders WHERE customer_id=?', (42,))]
            return self.reply(200, {'plan': plan})
        if route.path == '/health':
            return self.reply(200, {'status': 'ok'})
        if route.path == '/metrics':
            return self.reply(200, latest_metrics())
        if route.path == '/orders':
            parameters = parse_qs(route.query, keep_blank_values=True)
            values = parameters.get('customer_id', [])
            if (len(values) != 1 or len(values[0]) > 4 or
                    CUSTOMER_ID_PATTERN.fullmatch(values[0]) is None):
                return self.reply(400, {'error': 'Exactly one ASCII customer_id integer from 0 to 9999 is required'})
            customer_id = int(values[0])
            if not 0 <= customer_id <= 9999:
                return self.reply(400, {'error': 'customer_id must be from 0 to 9999'})
            orders, latency = lookup(customer_id)
            return self.reply(200, {'orders': orders, 'query_latency_ms': round(latency, 3)})
        return self.reply(404, {'error': 'not found'})


if __name__ == '__main__':
    initialize()
    host = os.getenv('AIOPS_HOST', '127.0.0.1')
    port = int(os.getenv('PORT', '8000'))
    print(f'OpsPulse dashboard: http://127.0.0.1:{port}', flush=True)
    if host not in ('127.0.0.1', 'localhost', '::1'):
        print('WARNING: AIOPS_HOST is not loopback. This demo has NO authentication.', flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
