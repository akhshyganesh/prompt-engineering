import contextlib
import http.server
import io
import json
import os
import pathlib
import re
import sys
import threading
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "evals"), str(ROOT / "implementations/python")]

import prompt_eval  # noqa: E402
from templates import content_templates  # noqa: E402

SUITE = str(ROOT / "evals/support_triage.json")
REPLAY = str(ROOT / "evals/sample_responses.json")


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = prompt_eval.main(list(args))
    return code, out.getvalue()


class EvalTool(unittest.TestCase):
    def test_checks(self):
        cases = [
            ("equals", "yes", " yes\n", "no"),
            ("contains", "Refund", "a refund", "nothing"),
            ("not_contains", "sorry", "done", "Sorry!"),
            ("regex", r"^\d+$", "42", "forty"),
            ("max_words", 2, "two words", "now three words"),
            ("json", {"a": 1}, '{"a": 1, "b": 2}', '{"a": 2}'),
            ("json", None, "{}", "[]"),
            ("json", None, "{}", "not json"),
        ]
        for kind, value, good, bad in cases:
            with self.subTest(kind=kind, bad=bad):
                check = {"type": kind, "value": value}
                self.assertIsNone(prompt_eval.run_check(check, good))
                self.assertTrue(prompt_eval.run_check(check, bad))
        with self.assertRaises(ValueError):
            prompt_eval.run_check({"type": "typo"}, "")

    def test_render(self):
        self.assertEqual(prompt_eval.render('{"k": "{{ x }}"}', {"x": "a\\1"}), '{"k": "a\\1"}')
        with self.assertRaises(ValueError):
            prompt_eval.render("{{missing}}", {})

    def test_replay_and_threshold(self):
        code, out = run(SUITE, "--replay", REPLAY, "--min-pass", "100")
        self.assertEqual(code, 0)
        self.assertIn("v1-vague: 0/3", out)
        self.assertIn("v2-specific: 3/3", out)

    def test_threshold_fails(self):
        with mock.patch.object(prompt_eval, "evaluate", return_value={"p": [("c", ["bad"])]}):
            self.assertEqual(run(SUITE, "--replay", REPLAY, "--min-pass", "50")[0], 1)

    def test_real_http_request(self):
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path, self.headers["Authorization"], body["model"]))
                data = json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        env = {"LLM_MODEL": "m", "LLM_API_KEY": "k",
               "LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1"}
        with mock.patch.dict(os.environ, env):
            run(SUITE, "--repeat", "2")
        self.assertEqual(len(seen), 12)
        self.assertEqual(seen[0], ("/v1/chat/completions", "Bearer k", "m"))


class Repo(unittest.TestCase):
    def test_templates(self):
        self.assertIn("a new client", content_templates.generate_email("follow-up", "kickoff", "a new client"))
        self.assertIn("LinkedIn", content_templates.generate_social_media_post("LinkedIn", "AI", "devs"))
        self.assertIn("Lamp", content_templates.generate_product_description("Lamp", "home", "renters"))
        with self.assertRaises(TypeError):
            content_templates.generate_blog_post("only a topic")

    def test_relative_links(self):
        broken = []
        for page in ROOT.rglob("*.md"):
            if "node_modules" in page.parts or "venv" in page.parts:
                continue
            for link in re.findall(r"\]\(([^)#\s]+)", page.read_text(encoding="utf-8")):
                if not re.match(r"https?:|mailto:", link) and not (page.parent / link).exists():
                    broken.append(f"{page.relative_to(ROOT)} -> {link}")
        self.assertEqual(broken, [])


if __name__ == "__main__":
    unittest.main()
