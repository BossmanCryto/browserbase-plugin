import importlib.util
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

script = Path(__file__).resolve().parents[1] / "skills/browserbase-research/scripts/browserbase.py"
spec = importlib.util.spec_from_file_location("browserbase", script)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

RUN_ID = "run-123"
AGENT_ID = "custom-agent"
SEARCH = "Find the official OpenAI API error codes guide."
SOURCE = {"url": "https://developers.openai.com/api/docs/guides/error-codes", "evidence": "API error codes guide"}


def run_data(status, **fields):
    return {"runId": RUN_ID, "status": status, **fields}


def response(payload):
    return io.BytesIO(json.dumps(payload).encode())


def http_error(status, payload, retry_after=None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return HTTPError("https://example.com", status, "Test error", headers, response(payload))


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(patch.stopall)
        patch.dict(
            "os.environ",
            {"BROWSERBASE_API_KEY": "browserbase-test-key", "BROWSERBASE_AGENT_ID": AGENT_ID},
            clear=True,
        ).start()
        patch.object(runner.time, "sleep").start()
        self.open = patch.object(runner.OPENER, "open").start()

    def invoke(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            exit_code = runner.main(args)
        return exit_code, out.getvalue(), err.getvalue()

    def test_find_creates_once_and_polls_through_rate_limit(self):
        result = {"found": True, "summary": "Located the official guide.", "sources": [SOURCE]}
        self.open.side_effect = [
            response(run_data("PENDING")),
            http_error(429, {}, retry_after="6"),
            response(run_data("RUNNING")),
            response(run_data("COMPLETED", result=result)),
        ]

        code, out, err = self.invoke("find", SEARCH)

        self.assertEqual(0, code)
        self.assertEqual(result, json.loads(out)["result"])
        self.assertIn(f"{RUN_ID}  RUNNING", err)
        requests = [call.args[0] for call in self.open.call_args_list]
        self.assertEqual(["POST", "GET", "GET", "GET"], [req.get_method() for req in requests])
        self.assertEqual(runner.BROWSERBASE_RUNS, requests[0].full_url)
        self.assertTrue(all(req.full_url.endswith("/" + RUN_ID) for req in requests[1:]))
        body = json.loads(requests[0].data)
        self.assertEqual(AGENT_ID, body["agentId"])
        self.assertIn("https://www.perplexity.ai/", body["task"])
        self.assertIn(SEARCH, body["task"])
        self.assertEqual(runner.SEARCH_SCHEMA, body["resultSchema"])
        runner.time.sleep.assert_any_call(6)

    def test_uncertain_create_failure_does_not_start_another_run(self):
        for outcome in [http_error(503, {}), io.BytesIO(b"truncated JSON")]:
            with self.subTest(outcome=type(outcome)):
                self.open.reset_mock()
                self.open.side_effect = [outcome]
                code, _, err = self.invoke("find", SEARCH)
                self.assertEqual(1, code)
                self.assertIn("before submitting again", err)
                self.open.assert_called_once()

    def test_status_recovers_from_network_and_gateway_errors(self):
        self.open.side_effect = [
            URLError("temporary connection error"),
            http_error(502, {}),
            response(run_data("RUNNING")),
        ]
        with patch.object(runner.random, "random", return_value=0):
            code, out, _ = self.invoke("status", RUN_ID)
        self.assertEqual(0, code)
        self.assertEqual("RUNNING", json.loads(out)["status"])
        self.assertEqual(3, self.open.call_count)
        self.assertEqual([3, 6], [call.args[0] for call in runner.time.sleep.call_args_list])

    def test_wait_reports_how_to_resume_after_auth_error(self):
        self.open.side_effect = http_error(401, {})
        code, _, err = self.invoke("wait", RUN_ID)
        self.assertEqual(1, code)
        self.assertIn(f"wait {RUN_ID}", err)
        self.open.assert_called_once()

    def test_completed_without_match(self):
        result = {"found": False, "summary": "Sources did not match.", "sources": []}
        self.open.return_value = response(run_data("COMPLETED", result=result))
        code, out, _ = self.invoke("wait", RUN_ID)
        self.assertEqual(3, code)
        self.assertEqual(result, json.loads(out)["result"])

    def test_completed_with_no_evidence_cannot_report_success(self):
        result = {"found": True, "summary": "Claimed a match.", "sources": []}
        self.open.return_value = response(run_data("COMPLETED", result=result))
        code, _, err = self.invoke("wait", RUN_ID)
        self.assertEqual(1, code)
        self.assertIn("expected search result and evidence", err)

    def test_completed_with_malformed_citation_cannot_report_success(self):
        for url in [
            "https://example.com/line\nbreak",
            "https://example.com:invalid/source",
            "https://trusted.example\\@other.example/source",
        ]:
            with self.subTest(url=url):
                result = {"found": True, "summary": "Claimed a match.", "sources": [{**SOURCE, "url": url}]}
                self.open.return_value = response(run_data("COMPLETED", result=result))
                code, _, err = self.invoke("wait", RUN_ID)
                self.assertEqual(1, code)
                self.assertIn("expected search result and evidence", err)

    def test_paused_run_returns_without_polling_again(self):
        self.open.return_value = response(run_data("PAUSED"))
        code, out, _ = self.invoke("wait", RUN_ID)
        self.assertEqual(4, code)
        self.assertEqual("PAUSED", json.loads(out)["status"])
        self.open.assert_called_once()

    def test_wait_expiry_exposes_run_id(self):
        self.open.return_value = response(run_data("RUNNING"))
        with patch.object(runner.time, "monotonic", side_effect=[0, 0, 0, 2]):
            code, _, err = self.invoke("wait", RUN_ID, "--wait-seconds", "1")
        self.assertEqual(4, code)
        self.assertIn(f"wait {RUN_ID}", err)

    def test_dry_run_works_without_credentials(self):
        with patch.dict("os.environ", clear=True):
            code, out, err = self.invoke("find", "--dry-run", SEARCH)
        self.assertEqual(0, code)
        self.assertEqual("", err)
        self.assertNotIn("agentId", json.loads(out))
        self.open.assert_not_called()

    def test_direct_dry_run_can_override_agent_and_set_pause_condition(self):
        code, out, _ = self.invoke(
            "find", "--dry-run", "--direct", "--agent-id", "different-agent",
            "--pause-when", "A source needs clarification.", SEARCH,
        )
        self.assertEqual(0, code)
        body = json.loads(out)
        self.assertEqual("different-agent", body["agentId"])
        self.assertEqual("A source needs clarification.", body["pauseWhen"])
        self.assertNotIn("perplexity.ai", body["task"])
        self.open.assert_not_called()

    def test_gemini_research_uses_gemini_and_a_saved_context(self):
        with patch.dict("os.environ", {"BROWSERBASE_CONTEXT_ID": "saved-context"}):
            code, out, _ = self.invoke("find", "--provider", "gemini", "--dry-run", SEARCH)
        body = json.loads(out)
        self.assertEqual(0, code)
        self.assertIn(runner.GEMINI_URL, body["task"])
        self.assertNotIn("perplexity.ai", body["task"])
        self.assertEqual(runner.SEARCH_SCHEMA, body["resultSchema"])
        self.assertEqual({"id": "saved-context", "persist": False}, body["browserSettings"]["context"])

    def test_ask_gemini_submits_once_and_returns_the_visible_answer(self):
        result = {"answered": True, "answer": "Four.", "blocker": ""}
        self.open.side_effect = [
            response(run_data("PENDING")),
            response(run_data("COMPLETED", result=result)),
        ]
        code, out, _ = self.invoke("ask-gemini", "What is 2 + 2?")
        self.assertEqual(0, code)
        self.assertEqual(result, json.loads(out)["result"])
        create, poll = [call.args[0] for call in self.open.call_args_list]
        self.assertEqual("POST", create.get_method())
        self.assertEqual("GET", poll.get_method())
        body = json.loads(create.data)
        self.assertEqual(runner.GEMINI_ANSWER_SCHEMA, body["resultSchema"])
        self.assertIn("What is 2 + 2?", body["task"])
        self.assertNotIn("browserSettings", body)

    def test_wait_recovers_a_gemini_answer_when_sign_in_is_required(self):
        result = {"answered": False, "answer": "", "blocker": "Google shows a sign-in screen."}
        self.open.return_value = response(run_data("COMPLETED", result=result))
        code, out, _ = self.invoke("wait", RUN_ID)
        self.assertEqual(3, code)
        self.assertEqual(result, json.loads(out)["result"])

    def test_ask_gemini_does_not_treat_a_blank_answer_as_success(self):
        result = {"answered": True, "answer": " ", "blocker": ""}
        self.open.return_value = response(run_data("COMPLETED", result=result))
        code, _, err = self.invoke("ask-gemini", "What is 2 + 2?")
        self.assertEqual(1, code)
        self.assertIn("invalid Gemini answer or blocker", err)

    def test_messages_preserve_pagination_and_encode_cursor(self):
        page = {"data": [], "nextSince": "next"}
        self.open.return_value = response(page)
        code, out, _ = self.invoke("messages", RUN_ID, "--since", "text&all=true", "--limit", "40")
        self.assertEqual(0, code)
        self.assertEqual(page, json.loads(out))
        request = self.open.call_args.args[0]
        self.assertEqual("GET", request.get_method())
        self.assertTrue(request.full_url.endswith("/messages?since=text%26all%3Dtrue&limit=40"))

    def test_resume_replies_once_and_polls_existing_run(self):
        result = {"found": True, "summary": "Located the official guide.", "sources": [SOURCE]}
        self.open.side_effect = [
            response(run_data("RUNNING")),
            response(run_data("COMPLETED", result=result)),
        ]
        code, out, _ = self.invoke("resume", RUN_ID, "--", "Use the public documentation.")
        self.assertEqual(0, code)
        self.assertEqual(RUN_ID, json.loads(out)["runId"])
        resume, poll = [call.args[0] for call in self.open.call_args_list]
        self.assertEqual(f"{runner.BROWSERBASE_RUNS}/{RUN_ID}/resume", resume.full_url)
        self.assertEqual({"task": "Use the public documentation."}, json.loads(resume.data))
        self.assertEqual("GET", poll.get_method())
        self.assertEqual(f"{runner.BROWSERBASE_RUNS}/{RUN_ID}", poll.full_url)

    def test_uncertain_resume_does_not_resubmit(self):
        self.open.side_effect = http_error(503, {})
        code, _, err = self.invoke("resume", RUN_ID, "Use public sources.")
        self.assertEqual(1, code)
        self.assertIn(f"status {RUN_ID}", err)
        self.open.assert_called_once()


if __name__ == "__main__":
    unittest.main()
