"""Test AI integration contracts without contacting an external model.

These are mock-based interface tests, not evidence of a real authenticated API call.
"""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import monitor
import agent_review


class _FakeResponse:
    output_text = 'Evidence: elevated p95. Validate using EXPLAIN QUERY PLAN before proposing an index.'


class _FakeClient:
    def __init__(self, api_key):
        if api_key != 'test-not-real':
            raise RuntimeError('Unexpected credential')
        self.responses = types.SimpleNamespace(create=self.create)

    def create(self, **kwargs):
        assert 'model' in kwargs and 'instructions' in kwargs and 'input' in kwargs
        return _FakeResponse()


class AgentInterfaceTests(unittest.TestCase):
    def test_ai_incident_is_explicitly_labelled_and_saved(self):
        tmp = tempfile.TemporaryDirectory()
        old = monitor.DATA, monitor.REPORT
        fake = types.SimpleNamespace(OpenAI=_FakeClient)
        try:
            monitor.DATA = Path(tmp.name)
            monitor.REPORT = monitor.DATA / 'incident_report.json'
            slow = {'samples': 20, 'mean_ms': 55, 'p95_ms': 73, 'threshold_ms': 25}
            with patch.dict(os.environ, {'OPENAI_API_KEY':'test-not-real', 'OPENAI_MODEL':'mock-model'}):
                with patch.dict(sys.modules, {'openai': fake}):
                    result = monitor.diagnose(slow, use_ai=True)
            self.assertEqual(result['analysis_mode'], 'OpenAI Responses API')
            self.assertEqual(result['model'], 'mock-model')
            self.assertIn('Evidence:', result['ai_analysis'])
            self.assertTrue(monitor.REPORT.is_file())
        finally:
            monitor.DATA, monitor.REPORT = old
            tmp.cleanup()

    def test_live_coding_review_requires_api_credentials(self):
        with patch.dict(os.environ, {'OPENAI_API_KEY': ''}):
            with self.assertRaisesRegex(RuntimeError, 'OPENAI_API_KEY'):
                agent_review.run_review()


if __name__ == '__main__':
    unittest.main()
