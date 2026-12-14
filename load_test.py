"""Run order requests sequentially and display latency summary."""
import argparse
import json
import statistics
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument('--url', default='http://127.0.0.1:8000')
parser.add_argument('--requests', type=int, default=20)
a = parser.parse_args()
latencies = []
for i in range(a.requests):
    with urllib.request.urlopen(f'{a.url}/orders?customer_id={100+i%50}', timeout=30) as r:
        latencies.append(json.load(r)['query_latency_ms'])
print(f'{len(latencies)} requests: mean={statistics.mean(latencies):.3f} ms; min={min(latencies):.3f} ms; max={max(latencies):.3f} ms')
