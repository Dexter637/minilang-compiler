import base64
from http.client import HTTPConnection
import json
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from minilang.bytecode import deserialize
from minilang.vm import execute
from minilang.web import MAX_REQUEST_BYTES, LoopbackHTTPServer, make_handler


class WorkbenchAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = LoopbackHTTPServer(("127.0.0.1", 0), make_handler(api_only=True))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request_json(self, path, payload=None, *, content_type="application/json"):
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(self.base_url + path, data=data, headers={"Content-Type": content_type})
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def test_health_and_fixed_examples(self):
        status, health = self.request_json("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health, {"ok": True, "service": "minilang"})

        status, response = self.request_json("/api/examples?filename=../../secrets")
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in response["examples"]], ["factorial", "control_flow"])
        self.assertIn("factorial(6)", response["examples"][0]["source"])
        self.assertIn("sum is ten", response["examples"][1]["source"])

    def test_compile_artifacts_roundtrip_and_vm_run(self):
        source = "int main() { print(42); return 7; }"
        status, response = self.request_json("/api/compile", {"source": source, "optimize": True})
        self.assertEqual(status, 200)
        self.assertTrue(response["ok"])
        self.assertEqual(response["diagnostics"], [])
        artifacts = response["artifacts"]
        self.assertIn("Program", artifacts["ast_text"])
        self.assertIn("func main#0", artifacts["ir_text"])
        self.assertIn("max_operand_stack", artifacts["bytecode_dump"])
        program = deserialize(base64.b64decode(artifacts["bytecode_base64"], validate=True))
        result = execute(program)
        self.assertEqual((result.output, result.exit_code), ("42\n", 7))

    def test_compile_reports_stable_diagnostic_and_codepoint_span(self):
        source = 'int main() {\n    print("😀");\n    return absent;\n}'
        status, response = self.request_json("/api/compile", {"source": source, "optimize": False})
        self.assertEqual(status, 200)
        self.assertFalse(response["ok"])
        diagnostic = response["diagnostics"][0]
        self.assertEqual(diagnostic["code"], "E_UNRESOLVED_NAME")
        self.assertEqual(diagnostic["filename"], "<playground>")
        self.assertEqual((diagnostic["span"]["start_line"], diagnostic["span"]["start_column"]), (3, 12))
        self.assertIsNone(response["artifacts"])

    def test_run_preserves_partial_output_and_runtime_diagnostic(self):
        source = "int main() { print(1); return 5 / 0; }"
        status, response = self.request_json("/api/run", {"source": source, "optimize": True})
        self.assertEqual(status, 200)
        self.assertTrue(response["compile_ok"])
        self.assertEqual(response["output"], "1\n")
        self.assertEqual(response["runtime_diagnostic"]["code"], "E_DIV_ZERO")
        self.assertFalse(response["runtime_diagnostic"]["source_location_available"])

    def test_request_validation_and_body_limit(self):
        status, response = self.request_json(
            "/api/compile", {"source": "", "optimize": True}, content_type="text/plain"
        )
        self.assertEqual((status, response["error"]["code"]), (400, "E_CONTENT_TYPE"))

        for payload in (
            {"source": "", "optimize": 1},
            {"source": "", "optimize": True, "command": "run"},
        ):
            status, response = self.request_json("/api/compile", payload)
            self.assertEqual(status, 400)
            self.assertEqual(response["error"]["code"], "E_BAD_REQUEST")

        connection = HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        connection.putrequest("POST", "/api/compile")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(MAX_REQUEST_BYTES + 1))
        connection.endheaders()
        response = connection.getresponse()
        self.assertEqual(response.status, 413)
        self.assertEqual(json.loads(response.read())["error"]["code"], "E_REQUEST_TOO_LARGE")
        connection.close()

    def test_unknown_api_route_is_json_404(self):
        status, response = self.request_json("/api/nope")
        self.assertEqual(status, 404)
        self.assertEqual(response["error"]["code"], "E_NOT_FOUND")

    def test_invalid_json_returns_a_stable_400(self):
        request = Request(
            self.base_url + "/api/compile",
            data=b"{not-json",
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 400)
        response = json.loads(caught.exception.read())
        self.assertEqual(response["error"]["code"], "E_BAD_REQUEST")

    def test_internal_exception_is_logged_but_not_returned(self):
        request = Request(
            self.base_url + "/api/compile",
            data=json.dumps({"source": "", "optimize": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with patch("minilang.web.compile_source", side_effect=RuntimeError("private compiler detail")):
            with self.assertLogs("minilang.web", level="ERROR") as captured:
                with self.assertRaises(HTTPError) as caught:
                    urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 500)
        payload = caught.exception.read().decode("utf-8")
        self.assertEqual(json.loads(payload)["error"]["code"], "E_INTERNAL")
        self.assertNotIn("private compiler detail", payload)
        self.assertIn("private compiler detail", "\n".join(captured.output))


if __name__ == "__main__":
    unittest.main()
