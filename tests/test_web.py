import http.server
import inspect
import json
import threading
import time
import unittest

from snow_watch.web import NoAnswer, ask


class Handler(http.server.BaseHTTPRequestHandler):
    seen = []

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        Handler.seen.append((self.command, self.path, dict(self.headers), body))
        if self.path == "/slow":  # Sends a byte now and then, so that no single wait is long.
            self.send_response(200)
            self.end_headers()
            for _ in range(20):
                try:
                    self.wfile.write(b" ")
                except OSError:
                    return
                time.sleep(0.1)
            return
        status, text = {"/good": (200, '{"a": [1]}'), "/text": (200, "<html>"), "/moved": (302, ""),
                        "/weather": (429, '{"error": true, "reason": "Too many requests"}'),
                        "/github": (403, '{"message": "No access"}'), "/bare": (500, "oops")}[self.path]
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/good")
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text.encode())

    do_POST = do_GET

    def log_message(self, *args):
        pass


class WebTest(unittest.TestCase):
    def setUp(self):
        Handler.seen.clear()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"

    def test_a_good_answer(self):
        self.assertEqual(ask("X", self.url + "/good"), {"a": [1]})
        [(method, _, headers, body)] = Handler.seen
        self.assertEqual((method, body), ("GET", b""))

    def test_sends_the_method_the_body_and_the_headers(self):
        ask("X", self.url + "/good", "POST", {"b": 2}, {"Authorization": "Bearer t"})
        [(method, _, headers, body)] = Handler.seen
        self.assertEqual((method, json.loads(body), headers["Authorization"]), ("POST", {"b": 2}, "Bearer t"))

    def test_problems_have_a_reason(self):
        for path, words in {"/weather": "HTTP 429 Too many requests", "/github": "HTTP 403 No access",
                            "/bare": "HTTP 500$", "/text": "JSONDecodeError"}.items():
            with self.subTest(path), self.assertRaisesRegex(NoAnswer, "X did not answer: " + words):
                ask("X", self.url + path)

    def test_nothing_listens(self):
        with self.assertRaisesRegex(NoAnswer, "refused"):
            ask("X", "http://127.0.0.1:9")

    def test_follows_no_other_address(self):
        with self.assertRaisesRegex(NoAnswer, "HTTP 302"):
            ask("X", self.url + "/moved", headers={"Authorization": "Bearer t"})
        self.assertEqual(len(Handler.seen), 1)

    def test_the_limit_of_a_request_is_30_seconds(self):
        self.assertEqual(inspect.signature(ask).parameters["seconds"].default, 30)

    def test_a_slow_answer_ends_after_the_limit(self):
        begin = time.monotonic()
        with self.assertRaisesRegex(NoAnswer, "no full answer after 0.3 seconds"):
            ask("X", self.url + "/slow", seconds=0.3)
        self.assertLess(time.monotonic() - begin, 1.5)


if __name__ == "__main__":
    unittest.main()
