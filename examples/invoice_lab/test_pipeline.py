import json
import threading
import unittest
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler, HTTPServer
import pipeline as p


class FlowTests(unittest.TestCase):
    def test_normal(self):
        r = p.run()
        self.assertEqual((r["state"], r["postings"], r["attempts"]), ("COMPLETED", 1, 1))
        self.assertEqual(r["access"]["policy"], "AP-01")
        self.assertNotIn("billing@", json.dumps(r))
        self.assertIn("<EMAIL_1>", r["safe"])

    def test_duplicate_after_retry(self):
        r = p.run("retry", repeat=True)
        self.assertEqual((r["postings"], r["attempts"], r["events"][-1]), (1, 2, "DUPLICATE_SKIPPED"))

    def test_permanent(self):
        r = p.run("permanent")
        self.assertEqual((r["state"], r["attempts"], r["postings"]), ("DLQ_FAILED", 1, 0))

    def test_boundary(self):
        self.assertEqual(p.run(base=826445)["postings"], 1)
        self.assertEqual(p.run(base=826446)["total"], 1000000)
        self.assertEqual(p.run(base=826446)["state"], "PENDING_HUMAN_APPROVAL")
        self.assertEqual(p.run(quality=84)["postings"], 0)
        self.assertEqual(p.run(quality=85)["postings"], 1)

    def test_approval_and_replay(self):
        r = p.run("approval", approve=True, repeat=True)
        self.assertEqual(r["events"], ["PENDING_HUMAN_APPROVAL", "COMPLETED", "DUPLICATE_SKIPPED"])
        self.assertEqual(r["postings"], 1)

    def test_approval_fault_is_quarantined(self):
        r = p.run("approval", approve=True, fault="transient_503")
        self.assertEqual((r["postings"], r["attempts"], r["state"]), (0, 1, "DLQ_FAILED"))

    def test_invalid_is_not_approvable(self):
        self.assertEqual(p.run("invalid", approve=True)["attempts"], 0)

    def test_unauthorized(self):
        r = p.run("denied", approve=True)
        self.assertIsNone(r["access"]["policy"])
        self.assertFalse(r["access"]["sql"])
        self.assertIsNone(r["route"])
        self.assertEqual(r["postings"], 0)

    @patch("ollama_client.classify", side_effect=AssertionError)
    def test_early_exit(self, _):
        for case in ("normal", "denied", "block"):
            p.run(case, use_ollama=True)
        r = p.run("block")
        self.assertIsNone(r["safe"])
        self.assertIsNone(r["access"])
        self.assertNotIn(p.MARKER, json.dumps(r))

    def test_llm_never_approves(self):
        with patch("ollama_client.classify", return_value={"status": "ok", "team": "finance_ap"}) as model:
            r = p.run("ambiguous", use_ollama=True, approve=True)
            model.assert_called_once_with(r["safe"])
            self.assertNotIn("@", r["safe"])
            self.assertEqual((r["state"], r["postings"]), ("ROUTE_REVIEW", 0))

    def test_config(self):
        for bad in (dict(base=0), dict(quality=True), dict(role="admin"), dict(approve="yes"),
                    dict(offset=1), dict(extra=1), dict(fault="slow")):
            with self.assertRaises(ValueError):
                p.run(**bad)

    def test_http_contract(self):
        # Local HTTP test double checks the wire format only, never benchmarked as inference.
        calls = []
        class Echo(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_POST(self):
                calls.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(200)
                self.end_headers()
                team = "procurement" if len(calls) == 1 else "unrecognized"
                data = {"done": True, "model": p.ollama_client.MODEL,
                        "message": {"content": json.dumps({"team": team})}}
                self.wfile.write(json.dumps(data).encode())
        with HTTPServer(("127.0.0.1", 0), Echo) as mock:
            worker = threading.Thread(target=mock.serve_forever, daemon=True)
            worker.start()
            try:
                first, second = [p.ollama_client.classify("test", port=mock.server_port) for _ in range(2)]
            finally:
                mock.shutdown()
                worker.join()
        self.assertEqual(first["team"], "procurement")
        self.assertEqual(second["status"], "unavailable")
        self.assertEqual(calls[0][0], "/api/chat")
        self.assertFalse(calls[0][1]["stream"])
        self.assertEqual(calls[0][1]["format"], p.ollama_client.SCHEMA)


if __name__ == "__main__":
    unittest.main()
