import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

from scripts.benchmark import bench_quality
from scripts.quality_guard import (
    compare_quality_trials,
    grade_answer,
    make_cases,
    parse_answer,
)


class QualityGuardTests(unittest.TestCase):
    def test_should_find_a_regression_hidden_by_a_tied_total_score(self):
        common = {"case": "fixture", "trial": 1, "expected": {"a": 1, "b": 2}}
        before = [{**common, "answer": '{"a":1,"b":0}'}]
        after = [{**common, "answer": '{"a":0,"b":2}'}]
        comparison = compare_quality_trials(before, after)
        self.assertFalse(comparison["no_field_regressions"])
        self.assertEqual(comparison["regressions"][0]["field"], "a")
        self.assertEqual(comparison["improvements"][0]["field"], "b")

    def test_should_reject_incomplete_or_incompatible_quality_comparisons(self):
        row = {"case": "fixture", "trial": 1, "expected": {"a": 1}, "answer": '{"a":1}'}
        with self.assertRaisesRegex(ValueError, "nonempty"):
            compare_quality_trials([row], [])
        with self.assertRaisesRegex(ValueError, "incompatible"):
            compare_quality_trials([row], [{**row, "expected": {"a": 2}}])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            compare_quality_trials([row, row], [row])
        with self.assertRaisesRegex(ValueError, "different fixture prompts"):
            compare_quality_trials(
                [{**row, "prompt_sha256": "one"}], [{**row, "prompt_sha256": "two"}]
            )

    def test_should_grade_the_last_complete_object_after_self_correction(self):
        answer = (
            'Draft: {"starts":{"A":5},"finish":7}\nFinal: {"starts":{"A":0},"finish":4}'
        )
        expected = {"starts": {"A": 0}, "finish": 4}
        self.assertTrue(grade_answer(answer, expected)["quality_passed"])
        self.assertEqual(parse_answer(answer + '\n{"unfinished":'), expected)

    def test_should_keep_field_diffs_and_reject_type_confusion(self):
        grade = grade_answer(
            '{"finish":true,"starts":{}}', {"finish": 1, "starts": {"A": 0}}
        )
        self.assertFalse(grade["quality_passed"])
        self.assertEqual(set(grade["diffs"]), {"finish", "starts"})
        self.assertFalse(grade_answer("No JSON here", {"finish": 11})["quality_passed"])

    def test_should_expose_constraint_failures_even_with_equal_total_scores(self):
        _, _, expected = make_cases()[1]
        grade = grade_answer('{"items":["A","D","F"],"cost":18,"value":46}', expected)
        self.assertFalse(grade["quality_passed"])
        self.assertEqual(set(grade["diffs"]), {"items", "cost", "value"})
        self.assertEqual(expected, {"items": ["B", "C", "F"], "cost": 12, "value": 32})
        self.assertEqual(
            make_cases()[2][2],
            {"released": 204, "closing": 109, "packs": 9, "remainder": 1},
        )

    def test_should_use_fixed_sampling_and_fail_truncated_correct_answers(self):
        requests = []
        expected = iter(case[2] for case in make_cases())

        def request(route, payload):
            requests.append((route, payload))
            return {
                "choices": [
                    {
                        "message": {"content": json.dumps(next(expected))},
                        "finish_reason": "length",
                    }
                ]
            }, 1

        args = SimpleNamespace(
            backend="strata", model="fixture", repeat=1, generated=384
        )
        trials = list(bench_quality(SimpleNamespace(request=request), args))
        self.assertTrue(all(not row["quality_passed"] for row in trials))
        self.assertTrue(all(all(row["checks"].values()) for row in trials))
        self.assertEqual(requests[0][1]["seed"], 2741)
        self.assertEqual(requests[0][1]["temperature"], 0)
        self.assertEqual(
            requests[0][1]["chat_template_kwargs"], {"enable_thinking": False}
        )
        expected = iter(case[2] for case in make_cases())
        args.quality_thinking = "on"
        list(bench_quality(SimpleNamespace(request=request), args))
        self.assertEqual(
            requests[-1][1]["chat_template_kwargs"], {"enable_thinking": True}
        )

    def test_should_not_accept_nonstandard_json_numbers(self):
        self.assertFalse(
            grade_answer('{"finish":NaN}', {"finish": 11})["quality_passed"]
        )
        self.assertFalse(
            grade_answer('{"finish":1e999}', {"finish": 11})["quality_passed"]
        )

    def test_should_save_all_cli_answers_and_fail_without_overwriting_evidence(self):
        expected = iter(case[2] for case in make_cases())
        broken = True

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                answer = next(expected)
                if broken and "finish" in answer:
                    answer = {**answer, "finish": 99}
                body = json.dumps(
                    {
                        "choices": [
                            {
                                "message": {"content": json.dumps(answer)},
                                "finish_reason": "stop",
                            }
                        ]
                    }
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            monitor = threading.Thread(target=server.serve_forever)
            monitor.start()
            try:
                with tempfile.TemporaryDirectory() as folder:
                    output = Path(folder) / "quality.json"
                    command = [
                        sys.executable,
                        "scripts/benchmark.py",
                        "strata",
                        "quality",
                        "--host",
                        f"http://127.0.0.1:{server.server_port}",
                        "--model",
                        "fixture",
                        "--version",
                        "fixture",
                        "--settings",
                        "fixture",
                        "--repeat",
                        "1",
                        "--output",
                        str(output),
                    ]
                    result = subprocess.run(
                        command, capture_output=True, text=True, timeout=25, check=False
                    )
                    self.assertNotEqual(result.returncode, 0)
                    report = json.loads(output.read_text())
                    self.assertEqual(report["status"], "failed")
                    self.assertEqual(report["summary"]["quality"]["passed_trials"], 2)
                    self.assertEqual(len(report["trials"]), 3)
                    self.assertEqual(
                        report["trials"][0]["diffs"]["finish"]["actual"], 99
                    )
                    before = output.read_bytes()
                    repeated = subprocess.run(
                        command, capture_output=True, text=True, timeout=25, check=False
                    )
                    self.assertNotEqual(repeated.returncode, 0)
                    self.assertEqual(output.read_bytes(), before)
                    expected = iter(case[2] for case in make_cases())
                    broken = False
                    passed_output = Path(folder) / "passed.json"
                    command[-1] = str(passed_output)
                    command.extend(["--quality-baseline", str(output)])
                    passed = subprocess.run(
                        command, capture_output=True, text=True, timeout=25, check=False
                    )
                    self.assertEqual(passed.returncode, 0, passed.stderr)
                    report = json.loads(passed_output.read_text())
                    self.assertEqual(report["status"], "complete")
                    self.assertTrue(report["summary"]["quality"]["all_passed"])
                    self.assertTrue(
                        report["quality_comparison"]["prompt_identity_verified"]
                    )
                    self.assertTrue(
                        report["quality_comparison"]["no_field_regressions"]
                    )
                    self.assertEqual(
                        report["quality_comparison"]["improvements"][0]["field"],
                        "finish",
                    )
            finally:
                server.shutdown()
                monitor.join()
