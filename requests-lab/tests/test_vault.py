import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from vault_client import read_database_secret


class VaultReaderTests(unittest.TestCase):
    def setUp(self):
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                test.seen_path = self.path
                test.seen_token = self.headers.get("X-Vault-Token")
                self.send_response(test.code)
                self.send_header("Content-Type", "application/json")
                if hasattr(test, "redirect"):
                    self.send_header("Location", test.redirect)
                self.end_headers()
                self.wfile.write(json.dumps(test.body).encode())

            def log_message(self, *_):
                pass

        self.code = 200
        self.body = {"data": {"data": {"username": "requests", "password": "local-test-secret"}}}
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.address = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_reads_nested_kv2_secret_with_token(self):
        self.assertEqual(read_database_secret(self.address, "test-token"),
                         {"username": "requests", "password": "local-test-secret"})
        self.assertEqual(self.seen_path, "/v1/secret/data/requests-db")
        self.assertEqual(self.seen_token, "test-token")

    def test_vault_error_does_not_reveal_body_or_token(self):
        self.code = 403
        self.body = {"errors": ["local-test-secret test-token"]}
        with self.assertRaises(RuntimeError) as error:
            read_database_secret(self.address, "test-token")
        self.assertNotIn("local-test-secret", str(error.exception))
        self.assertNotIn("test-token", str(error.exception))

    def test_missing_password_stops_startup(self):
        self.body = {"data": {"data": {"username": "requests"}}}
        with self.assertRaisesRegex(RuntimeError, "корректного секрета"):
            read_database_secret(self.address, "test-token")

    def test_redirect_does_not_forward_token(self):
        self.code = 302
        self.redirect = self.address + "/other"
        with self.assertRaisesRegex(RuntimeError, "HTTP 302"):
            read_database_secret(self.address, "test-token")
        self.assertEqual(self.seen_path, "/v1/secret/data/requests-db")


if __name__ == "__main__":
    unittest.main()
