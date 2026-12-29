"""检查本地接口能否返回例题结果。"""

from __future__ import annotations

import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from app import HOST, Handler, solve_payload
from examples import EXAMPLES


class AppTests(unittest.TestCase):
    def test_solve_payload_example2(self):
        example = EXAMPLES[1]
        data = solve_payload({"elements": example["elements"], "method": "both"})
        self.assertTrue(data["ok"])
        self.assertAlmostEqual(data["nodal"]["voltages"]["2"], 4.8)
        self.assertAlmostEqual(data["mesh"]["voltages"]["3"], 2.4)
        self.assertTrue(data["nodal"]["equations"])
        self.assertTrue(data["mesh"]["equations"])

    def test_http_solve(self):
        server = ThreadingHTTPServer((HOST, 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            conn = HTTPConnection(HOST, port, timeout=5)
            body = json.dumps(
                {"elements": EXAMPLES[0]["elements"], "method": "nodal"}
            ).encode("utf-8")
            conn.request("POST", "/api/solve", body=body, headers={"Content-Type": "application/json"})
            response = conn.getresponse()
            payload = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertAlmostEqual(payload["nodal"]["voltages"]["2"], 5.0)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
