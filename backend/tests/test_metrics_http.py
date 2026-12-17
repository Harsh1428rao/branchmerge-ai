"""Verify the actual internal metrics HTTP server without Docker."""
import os
import socket
import unittest
import urllib.request
import urllib.error
from unittest.mock import patch
from observability import start_metrics,stop_metrics

class MetricsHTTPTests(unittest.TestCase):
    def test_scrape_and_reject_other_paths(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        with patch.dict(os.environ,{"METRICS_PORT":str(port)}):
            server=start_metrics()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/metrics",timeout=5) as r:
                self.assertIn("text/plain",r.headers["Content-Type"])
                self.assertIn("branchmerge_http_inflight",r.read().decode())
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/anything",timeout=5)
            self.assertEqual(cm.exception.code,404)
        finally:stop_metrics(server)

    def test_disabled_by_default(self):
        with patch.dict(os.environ,{"METRICS_PORT":"0"}):
            self.assertIsNone(start_metrics())
