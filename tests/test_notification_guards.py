"""Behavior checks for notification trust, delivery state and fresh audit evidence."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

from scripts import audit_pipeline as audit
from scripts import notify_telegram as notify


class NotificationGuards(unittest.TestCase):
    def test_actual_entrypoint_rejects_untrusted_event_without_sending(self):
        trusted = {"name": "Shadow Audit Scheduled Run", "head_repository": {"full_name": "o-ocn/loon-rules"}, "head_branch": "main", "event": "schedule"}
        variants = [
            {**trusted, "event": "pull_request"},
            {**trusted, "head_repository": {"full_name": "foreign/repository"}},
            {**trusted, "head_branch": "other"},
            {**trusted, "name": "Other workflow"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            event_file = Path(directory) / "event.json"
            environment = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_PATH": str(event_file), "GITHUB_EVENT_NAME": "workflow_run", "GITHUB_REPOSITORY": "o-ocn/loon-rules"}
            for run in variants:
                event_file.write_text(json.dumps({"workflow_run": run}))
                with self.subTest(run=run), patch.dict(os.environ, environment), patch.object(notify, "send_telegram_message") as send, contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as caught:
                        notify.main()
                    self.assertEqual(caught.exception.code, 0)
                    send.assert_not_called()
            event_file.write_text(json.dumps({"workflow_run": trusted}))
            with patch.dict(os.environ, environment):
                self.assertTrue(notify.trusted_runtime_event())

    def test_recovery_clears_all_workflow_steps_and_recurrence_is_delivered(self):
        workflow = "Shadow Audit Scheduled Run"
        with tempfile.TemporaryDirectory() as directory:
            state_path = str(Path(directory) / "alerts.json")
            state = notify.AlertDeduplicator(state_path)
            for key in [workflow + "::Audit", workflow + "::Tests", "Other::Build"]:
                state.mark_sent(key)
            state.save()
            arguments = ["notify", "--event-type", "workflow_run", "--workflow-name", workflow, "--dedup-state-file", state_path]
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), patch.object(sys, "argv", arguments + ["--conclusion", "success"]), patch.object(notify, "send_telegram_message") as send, contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    notify.main()
                self.assertEqual(caught.exception.code, 0)
                send.assert_not_called()
            self.assertEqual(set(notify.AlertDeduplicator(state_path).state), {"Other::Build"})
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), patch.object(sys, "argv", arguments + ["--failed-step", "Audit", "--conclusion", "failure"]), patch.object(notify, "send_telegram_message", return_value=(True, "SUCCESS")) as send, contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    notify.main()
                self.assertEqual(caught.exception.code, 0)
                send.assert_called_once()

    def test_failed_delivery_does_not_store_sent_state(self):
        with tempfile.TemporaryDirectory() as directory:
            state_path = str(Path(directory) / "state.json")
            arguments = ["notify", "--event-type", "workflow_run", "--conclusion", "failure", "--workflow-name", "Shadow Audit Scheduled Run", "--dedup-state-file", state_path]
            with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}), patch.object(sys, "argv", arguments), patch.object(notify, "send_telegram_message", return_value=(False, "FAILED")), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    notify.main()
                self.assertEqual(caught.exception.code, 1)
            self.assertEqual(notify.AlertDeduplicator(state_path).state, {})

    def test_api_error_code_cannot_echo_response_secrets(self):
        sensitive = "response-body-private-value"
        response = MagicMock()
        response.status = 200
        response.read.return_value = json.dumps({"ok": False, "error_code": sensitive, "description": sensitive}).encode()
        response.__enter__.return_value = response
        output = io.StringIO()
        with patch.object(notify.urllib.request, "urlopen", return_value=response), patch.object(notify.time, "sleep"), contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            success, reason = notify.send_telegram_message("fake-token", "fake-chat", "probe")
        self.assertFalse(success)
        self.assertNotIn(sensitive, output.getvalue() + reason)

    def test_invalid_parsed_fetch_preserves_last_good_cache(self):
        valid = "DOMAIN,one.cn\nDOMAIN,two.cn\n"
        url = "https://example.test/rules"
        response = MagicMock()
        response.status = 200
        response.read.return_value = b"not-a-rule\nstill-not-a-rule\ninvalid\n"
        response.__enter__.return_value = response
        with tempfile.TemporaryDirectory() as directory:
            cache_file = Path(directory) / (hashlib.sha256(url.encode()).hexdigest()[:16] + ".list")
            cache_file.write_text(valid)
            with patch.object(audit, "UPSTREAM_CACHE_DIR", directory), patch.object(audit.urllib.request, "urlopen", return_value=response):
                text, cached = audit.fetch_source_text(url, min_rules=2)
            self.assertTrue(cached)
            self.assertEqual(text, valid)
            self.assertEqual(cache_file.read_text(), valid)

    def test_partial_invalid_source_does_not_enter_aggregation_and_receipt_is_fresh(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "config").mkdir()
            (root / "config" / "upstream_sources.yml").write_text("providers:\n  good:\n    url: https://example.test/good\n    expected_min_rules: 1\n  bad:\n    url: https://example.test/bad\n    expected_min_rules: 2\n")
            engine = MagicMock()
            engine.evaluate.return_value = {"decision": "REVIEW", "confidence_score": 60, "reason": "fixture", "stage": "fixture"}
            def fetch(url, **kwargs):
                return ("DOMAIN,good.cn\n" if url.endswith("good") else "DOMAIN,bad-only.cn\n"), False
            receipt_path = root / "receipt.json"
            environment = {"SHADOW_HEALTH_RECEIPT": str(receipt_path), "GITHUB_RUN_ID": "guard-run"}
            with patch.object(audit, "BASE_DIR", directory), patch.object(audit, "AUDIT_DIR", str(root / "audit")), patch.object(audit, "STATE_DIR", str(root / "state")), patch.object(audit, "ScoreEngine", return_value=engine), patch.object(audit, "fetch_source_text", side_effect=fetch), patch.dict(os.environ, environment), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    audit.run_shadow_audit()
                self.assertEqual(caught.exception.code, 1)
            engine.evaluate.assert_called_once()
            self.assertEqual(engine.evaluate.call_args.args[1], "good.cn")
            receipt = json.loads(receipt_path.read_text())
            self.assertEqual(receipt["run_id"], "guard-run")
            state_file = root / "state" / "upstream_state.json"
            self.assertEqual(receipt["files"]["state"], hashlib.sha256(state_file.read_bytes()).hexdigest())
            self.assertIsNone(json.loads(state_file.read_text())["sources"]["bad"]["last_synced_at"])


class WorkflowStateTests(unittest.TestCase):
    rules_name = "Sync Upstream and Build Loon Rules"
    shadow_name = "Shadow Audit Scheduled Run"

    def run_row(self, name, number, conclusion="success", attempt=1):
        return {"id": number, "run_number": number, "run_attempt": attempt, "name": name,
                "status": "completed", "conclusion": conclusion, "event": "schedule",
                "head_branch": "main", "head_repository": {"full_name": "o-ocn/loon-rules"}}

    def api(self, path, token):
        if "/jobs?" in path:
            number = int(path.split("/")[1])
            failed = number == 2
            jobs = [{"name": "build-and-validate",
                "conclusion": "failure" if failed else "success",
                "completed_at": f"2026-01-0{number}T00:00:00Z",
                "steps": [{"name": "Commit and Push if Changed", "conclusion": "failure" if failed else "success"}]}]
            if number != 4:
                jobs.append({"name": "Cloudflare Pages deployment", "conclusion": "skipped" if failed else "success",
                    "completed_at": f"2026-01-0{number}T00:00:00Z", "steps": [
                    {"name": "Deploy verified release to Cloudflare Pages", "conclusion": "success"},
                    {"name": "Verify public Cloudflare Pages release", "conclusion": "success"}]})
            return {"total_count": len(jobs), "jobs": jobs}
        if "sync-and-build" in path:
            return {"workflow_runs": [self.run_row(self.rules_name, 3), self.run_row(self.rules_name, 2, "failure"), self.run_row(self.rules_name, 1)]}
        if "shadow-audit" in path:
            return {"workflow_runs": [self.run_row(self.shadow_name, 4)]}
        raise AssertionError(path)

    def test_aggregate_and_recovery_without_cache(self):
        with patch.object(notify, "github_json", side_effect=self.api):
            snapshot, recovery, step, stale = notify.collect_workflow_state("fake", self.run_row(self.rules_name, 3))
        self.assertTrue(recovery)
        self.assertFalse(stale)
        self.assertEqual(snapshot["observedAt"], notify.completed_millis("2026-01-04T00:00:00Z"))
        self.assertEqual(snapshot["lastRulesWebsiteSuccessAt"], notify.completed_millis("2026-01-03T00:00:00Z"))
        self.assertEqual(snapshot["rules"]["lastSuccessAt"], snapshot["lastRulesWebsiteSuccessAt"])
        self.assertEqual(snapshot["shadow"]["status"], "success")
        self.assertNotIn("fake", json.dumps(snapshot))

    def test_old_callback_cannot_resolve_newer_report(self):
        with patch.object(notify, "github_json", side_effect=self.api):
            snapshot, recovery, _, stale = notify.collect_workflow_state("fake", self.run_row(self.rules_name, 1))
        self.assertTrue(stale)
        self.assertFalse(recovery)
        self.assertEqual(snapshot["rules"]["completedAt"], notify.completed_millis("2026-01-03T00:00:00Z"))

    def test_success_after_success_does_not_recover(self):
        def api(path, token):
            data = self.api(path, token)
            if "sync-and-build" in path:
                data["workflow_runs"][1]["conclusion"] = "success"
            return data
        with patch.object(notify, "github_json", side_effect=api):
            self.assertFalse(notify.collect_workflow_state("fake", self.run_row(self.rules_name, 3))[1])

    def test_same_run_retry_uses_previous_attempt(self):
        def api(path, token):
            if path == "runs/3/attempts/1":
                return self.run_row(self.rules_name, 3, "failure", 1)
            data = self.api(path, token)
            if "sync-and-build" in path:
                data["workflow_runs"][0]["run_attempt"] = 2
            return data
        with patch.object(notify, "github_json", side_effect=api):
            self.assertTrue(notify.collect_workflow_state("fake", self.run_row(self.rules_name, 3, attempt=2))[1])

    def test_cancelled_attempt_between_failure_and_success_does_not_hide_recovery(self):
        calls = []
        def api(path, token):
            calls.append(path)
            if path == "runs/3/attempts/2":
                return self.run_row(self.rules_name, 3, "cancelled", 2)
            if path == "runs/3/attempts/1":
                return self.run_row(self.rules_name, 3, "failure", 1)
            data = self.api(path, token)
            if "sync-and-build" in path:
                data["workflow_runs"][0]["run_attempt"] = 3
            return data
        with patch.object(notify, "github_json", side_effect=api):
            self.assertTrue(notify.collect_workflow_state("fake", self.run_row(self.rules_name, 3, attempt=3))[1])
        self.assertIn("runs/3/attempts/2", calls)
        self.assertIn("runs/3/attempts/1", calls)

    def test_latest_unknown_or_incomplete_does_not_publish(self):
        for mode in ("untrusted", "missing_jobs", "missing_completion", "skipped_success"):
            def api(path, token):
                data = self.api(path, token)
                if mode == "untrusted" and "shadow-audit" in path:
                    data["workflow_runs"][0]["head_branch"] = "other"
                if "/jobs?" in path:
                    if mode == "missing_jobs": data["total_count"] += 1
                    if mode == "missing_completion": data["jobs"][0]["completed_at"] = None
                    if mode == "skipped_success": data["jobs"][0]["conclusion"] = "skipped"
                return data
            with self.subTest(mode=mode), patch.object(notify, "github_json", side_effect=api):
                with self.assertRaises(ValueError):
                    notify.collect_workflow_state("fake", self.run_row(self.rules_name, 3))

    def test_unknown_failure_step_is_not_copied_to_summary(self):
        row = self.run_row(self.rules_name, 2, "failure")
        def api(path, token):
            data = self.api(path, token)
            data["jobs"][0]["steps"][0]["name"] = "secret=private-token https://private.example"
            return data
        with patch.object(notify, "github_json", side_effect=api):
            report, _ = notify.run_report(row, "fake")
        self.assertEqual(report["reason"], "更新检查未通过，具体原因待核实")
        self.assertNotIn("private", json.dumps(report))

    def test_skipped_website_is_not_last_success(self):
        def api(path, token):
            data = self.api(path, token)
            if path.startswith("runs/3/"):
                data["jobs"][1]["steps"][0]["conclusion"] = "skipped"
            return data
        with patch.object(notify, "github_json", side_effect=api):
            snapshot, recovery, _, _ = notify.collect_workflow_state("fake", self.run_row(self.rules_name, 3))
        self.assertEqual(snapshot["rules"]["status"], "unknown")
        self.assertEqual(snapshot["lastRulesWebsiteSuccessAt"], notify.completed_millis("2026-01-01T00:00:00Z"))
        self.assertFalse(recovery)

    def test_no_success_history_uses_null_not_current_time(self):
        def api(path, token):
            if "status=success" in path:
                return {"workflow_runs": []}
            data = self.api(path, token)
            if "sync-and-build" in path:
                data["workflow_runs"] = [self.run_row(self.rules_name, 2, "failure")]
            return data
        with patch.object(notify, "github_json", side_effect=api):
            snapshot, _, _, _ = notify.collect_workflow_state("fake", self.run_row(self.rules_name, 2, "failure"))
        self.assertIsNone(snapshot["lastRulesWebsiteSuccessAt"])
        self.assertEqual(snapshot["rules"]["reason"], "更新结果未能保存到仓库")

    def test_state_request_contract_and_unknown_response(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b'{"ok":true}'
        response.__enter__.return_value = response
        with patch.object(notify.urllib.request, "urlopen", return_value=response) as request:
            self.assertTrue(notify.send_notifyhub_state("https://hub.example", "fake", {"observedAt": 123}))
        payload = json.loads(request.call_args.args[0].data)
        self.assertEqual(payload, {"project": "loon-rules", "snapshot": {"observedAt": 123}})
        self.assertEqual(request.call_args.args[0].get_header("User-agent"), "Loon-Rules-Alerter/2.0")
        for body in (b"not-json", b"[]", b'{"ok":false}'):
            response.read.return_value = body
            with patch.object(notify.urllib.request, "urlopen", return_value=response) as request:
                self.assertFalse(notify.send_notifyhub_state("https://hub.example", "fake", {}))
            request.assert_called_once()

    def invoke(self, directory, conclusion, recovery=False, stale=False, delivery=True, state=True, error=False, reason="fixture"):
        event_file = Path(directory) / "event.json"
        event_file.write_text(json.dumps({"workflow_run": self.run_row(self.rules_name, 3, conclusion)}))
        state_file = str(Path(directory) / "dedup.json")
        argv = ["notify", "--event-type", "workflow_run", "--workflow-name", self.rules_name,
                "--conclusion", conclusion, "--dedup-state-file", state_file]
        environment = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_PATH": str(event_file), "GH_TOKEN": "fake",
                       "NOTIFY_HUB_URL": "https://notify.example", "NOTIFY_HUB_KEY": "fake-key"}
        with patch.dict(os.environ, environment), patch.object(notify, "trusted_runtime_event", return_value=True), \
             patch.object(sys, "argv", argv), patch.object(notify, "collect_workflow_state", side_effect=ValueError("fixture") if error else None,
                  return_value=({"observedAt": 123, "rules": {"completedAt": 1767225600000},
                      "shadow": {"completedAt": 1767225600000}}, recovery, "Commit and Push if Changed", stale)), \
             patch.object(notify, "send_notifyhub_state", return_value=state) as publish, \
             patch.object(notify, "send_notifyhub_message", return_value=(delivery, reason)) as send, \
             contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                notify.main()
        return caught.exception.code, publish, send, notify.AlertDeduplicator(state_file).state

    def test_state_failure_diagnostics_are_fixed_and_secret_free(self):
        private = "private-secret-body-value"
        output = io.StringIO()
        with patch.object(notify.urllib.request, "urlopen") as request, contextlib.redirect_stdout(output):
            self.assertFalse(notify.send_notifyhub_state("", private, {}))
            self.assertFalse(notify.send_notifyhub_state("https://hub.example", "", {}))
        self.assertEqual(output.getvalue().count("STATE_CREDENTIALS_MISSING"), 2)
        request.assert_not_called()
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        cases = [
            (urllib.error.HTTPError("https://" + private, 403, private, {}, io.BytesIO(private.encode())), None, "STATE_HTTP_ERROR status=403 code=UNCLASSIFIED EDGE_RESPONSE=false"),
            (urllib.error.HTTPError("https://" + private, 504, private, {}, None), None, "STATE_HTTP_ERROR status=504 code=UNCLASSIFIED EDGE_RESPONSE=false"),
            (None, json.dumps({"ok": False, "error": private}).encode(), "STATE_RESPONSE_NOT_OK status=200"),
            (OSError(private), None, "STATE_EXCEPTION type=OSError"),
            (None, private.encode(), "STATE_EXCEPTION type=JSONDecodeError"),
        ]
        for error, body, expected in cases:
            response.read.return_value = body
            output = io.StringIO()
            with self.subTest(expected=expected), patch.object(notify.urllib.request, "urlopen", side_effect=error,
                 return_value=response) as request, contextlib.redirect_stdout(output):
                self.assertFalse(notify.send_notifyhub_state("https://hub.example", private, {}))
            request.assert_called_once()
            self.assertEqual(output.getvalue().splitlines(), ["[*] STATE_ENDPOINT OTHER", "[!] " + expected])
            self.assertNotIn(private, output.getvalue())

    def test_http_error_code_is_bounded_and_whitelisted(self):
        private = "private-secret-body-value"
        allowed = ["INVALID_API_KEY", "PROJECT_DISABLED", "PROJECT_NOT_FOUND", "FORBIDDEN", "UNAUTHORIZED", "INVALID_OBSERVATION"]
        cases = [(json.dumps({"code": code, "error": private}).encode(), code) for code in allowed]
        cases += [(json.dumps({"code": private, "error": private}).encode(), "UNCLASSIFIED"),
                  (json.dumps({"code": {"secret": private}}).encode(), "UNCLASSIFIED"),
                  (private.encode(), "UNCLASSIFIED"),
                  ((" " * 8192 + json.dumps({"code": "FORBIDDEN"})).encode(), "UNCLASSIFIED")]
        for body, expected in cases:
            error = urllib.error.HTTPError("https://" + private, 403, private, {}, io.BytesIO(body))
            output = io.StringIO()
            with self.subTest(expected=expected), patch.object(notify.urllib.request, "urlopen", side_effect=error) as request, contextlib.redirect_stdout(output):
                self.assertFalse(notify.send_notifyhub_state("https://hub.example", private, {}))
            request.assert_called_once()
            self.assertEqual(output.getvalue().splitlines(), ["[*] STATE_ENDPOINT OTHER",
                "[!] STATE_HTTP_ERROR status=403 code=" + expected + " EDGE_RESPONSE=false"])
            self.assertNotIn(private, output.getvalue())

    def test_state_endpoint_and_edge_response_are_boolean_only(self):
        private = "private-secret-body-value"
        cases = [({"Server": "cloudflare"}, private, "true"),
                 ({"CF-Ray": private}, private, "true"),
                 ({}, "Error code: 1020 " + private, "true"),
                 ({"Server": private}, private, "false")]
        for url, endpoint in (("https://notify-hub.o-ous.workers.dev", "MATCHED"), ("https://notify-hub.o-ous.workers.dev/", "MATCHED"), ("https://" + private, "OTHER")):
            for headers, body, expected in cases:
                output = io.StringIO()
                error = urllib.error.HTTPError(url, 403, private, headers, io.BytesIO(body.encode()))
                with self.subTest(endpoint=endpoint, edge=expected), patch.object(notify.urllib.request, "urlopen", side_effect=error) as request, contextlib.redirect_stdout(output):
                    self.assertFalse(notify.send_notifyhub_state(url, private, {}))
                request.assert_called_once()
                self.assertEqual(request.call_args.args[0].get_header("User-agent"), "Loon-Rules-Alerter/2.0")
                self.assertEqual(output.getvalue().splitlines(), ["[*] STATE_ENDPOINT " + endpoint,
                    "[!] STATE_HTTP_ERROR status=403 code=UNCLASSIFIED EDGE_RESPONSE=" + expected])
                self.assertNotIn(private, output.getvalue())

    def test_normal_success_only_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            code, publish, send, _ = self.invoke(directory, "success")
        self.assertEqual(code, 0)
        publish.assert_called_once()
        send.assert_not_called()

    def test_failed_state_report_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as directory:
            code, _, send, _ = self.invoke(directory, "success", state=False)
        self.assertEqual(code, 1)
        send.assert_not_called()

    def test_failure_dedup_still_updates_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            self.invoke(directory, "failure")
            code, publish, send, state = self.invoke(directory, "failure")
        self.assertEqual(code, 0)
        publish.assert_called_once()
        send.assert_not_called()
        self.assertTrue(state)

    def test_recovery_is_silent_resolved_and_repeat_is_suppressed(self):
        with tempfile.TemporaryDirectory() as directory:
            self.invoke(directory, "failure")
            code, _, send, state = self.invoke(directory, "success", recovery=True)
            _, _, repeat, _ = self.invoke(directory, "success", recovery=True)
        self.assertEqual(code, 0)
        self.assertEqual(send.call_args.kwargs["level"], "success")
        self.assertTrue(send.call_args.kwargs["resolved"])
        self.assertEqual(send.call_args.kwargs["incident_key"], "loon-rules:rules")
        self.assertFalse(any(key.startswith(self.rules_name + "::") for key in state))
        repeat.assert_not_called()

    def test_failed_recovery_keeps_failure_state(self):
        with tempfile.TemporaryDirectory() as directory:
            self.invoke(directory, "failure")
            code, _, _, state = self.invoke(directory, "success", recovery=True, delivery=False)
        self.assertEqual(code, 1)
        self.assertTrue(any(key.startswith(self.rules_name) for key in state))
        self.assertFalse(any(key.startswith("recovery::") for key in state))

    def test_unknown_latest_does_not_report_but_failure_still_notifies(self):
        with tempfile.TemporaryDirectory() as directory:
            code, publish, send, _ = self.invoke(directory, "failure", error=True)
        self.assertEqual(code, 1)
        publish.assert_not_called()
        send.assert_called_once()

    def test_unknown_delivery_is_persisted_and_same_source_is_not_retried(self):
        for conclusion, recovery in (("failure", False), ("success", True)):
            with self.subTest(conclusion=conclusion), tempfile.TemporaryDirectory() as directory:
                if recovery:
                    self.invoke(directory, "failure")
                code, _, send, state = self.invoke(directory, conclusion, recovery=recovery,
                    delivery=False, reason="DELIVERY_UNCERTAIN")
                kind = "recovery" if recovery else "failure"
                key = f"loon:rules:3:1:{kind}"
                self.assertEqual(code, 1)
                self.assertEqual(send.call_args.kwargs["delivery_key"], key)
                self.assertEqual(state[key], {"delivery": "unknown"})
                self.assertNotIn("last_sent_epoch", state[key])
                code, _, repeat, _ = self.invoke(directory, conclusion, recovery=recovery)
                self.assertEqual(code, 1)
                repeat.assert_not_called()

    def test_state_collection_failure_preserves_failure_ledger(self):
        for error, state_ok in ((True, True), (False, False)):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                _, _, _, before = self.invoke(directory, "failure")
                code, _, send, after = self.invoke(directory, "success", recovery=True, error=error, state=state_ok)
            self.assertEqual(code, 1)
            send.assert_not_called()
            self.assertEqual(before, after)

    def test_delivery_key_is_stable_even_without_local_cache(self):
        keys = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as directory:
                _, _, send, _ = self.invoke(directory, "failure")
                keys.append(send.call_args.kwargs["delivery_key"])
        self.assertEqual(keys, ["loon:rules:3:1:failure"] * 2)

    def test_same_source_payload_is_constant_across_changed_notification_time(self):
        payloads = []
        real_datetime = notify.datetime
        response = MagicMock()
        response.status = 200
        response.read.return_value = b'{"ok":true}'
        response.__enter__.return_value = response
        with patch.object(notify, "datetime", wraps=real_datetime) as clock:
            clock.now.side_effect = [real_datetime(2026, 1, 10), real_datetime(2026, 1, 20)]
            for _ in range(2):
                with tempfile.TemporaryDirectory() as directory:
                    _, _, send, _ = self.invoke(directory, "failure")
                with patch.object(notify.urllib.request, "urlopen", return_value=response) as request:
                    notify.send_notifyhub_message(**send.call_args.kwargs)
                payloads.append(json.loads(request.call_args.args[0].data))
        self.assertEqual(payloads[0], payloads[1])
        self.assertEqual(payloads[0]["deliveryKey"], "loon:rules:3:1:failure")
        self.assertIn("2026-01-01 00:00:00 UTC", payloads[0]["message"])
        self.assertNotIn("2026-01-10", payloads[0]["message"])
        self.assertNotIn("2026-01-20", payloads[1]["message"])

    def test_delivery_key_payload_and_always_cache_save_contract(self):
        response = MagicMock()
        response.status = 200
        response.read.return_value = b'{"ok":true}'
        response.__enter__.return_value = response
        with patch.object(notify.urllib.request, "urlopen", return_value=response) as request:
            notify.send_notifyhub_message("https://hub.example", "fake", "恢复", "已恢复",
                level="success", resolved=True, delivery_key="loon:rules:3:1:recovery")
        payload = json.loads(request.call_args.args[0].data)
        self.assertEqual(payload["deliveryKey"], "loon:rules:3:1:recovery")
        self.assertTrue(payload["silent"])
        workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "notify-exceptions.yml"
        text = workflow.read_text(encoding="utf-8")
        self.assertIn("uses: actions/cache/restore@v4", text)
        self.assertIn("if: always()\n        uses: actions/cache/save@v4", text)

    def test_stale_and_cancelled_only_report(self):
        for conclusion, stale in (("success", True), ("cancelled", False)):
            with self.subTest(conclusion=conclusion), tempfile.TemporaryDirectory() as directory:
                code, publish, send, _ = self.invoke(directory, conclusion, stale=stale)
            self.assertEqual(code, 0)
            publish.assert_called_once()
            send.assert_not_called()

    def test_failure_text_has_fixed_chinese_reason(self):
        text = notify.build_alert_message("workflow_run", {"workflow_name": self.rules_name,
            "failed_step": "Commit and Push if Changed", "conclusion": "failure"})
        self.assertIn("结果: 失败", text)
        self.assertIn("更新结果未能保存到仓库", text)

    def test_unknown_delivery_not_retried_or_leaked(self):
        response = MagicMock()
        response.status = 200
        response.__enter__.return_value = response
        cases = [b"not-json-private", b"{}", json.dumps({"ok": False, "deliveryUncertain": True}).encode(),
                 urllib.error.HTTPError("https://private", 504, "private", {}, None), OSError("private")]
        for value in cases:
            response.read.return_value = value if isinstance(value, bytes) else b""
            with self.subTest(value=value), patch.object(notify.urllib.request, "urlopen",
                 side_effect=value if isinstance(value, Exception) else None, return_value=response) as request, \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                ok, reason = notify.send_notifyhub_message("https://hub.example", "private-key", "标题", "正文")
            self.assertFalse(ok)
            self.assertEqual(reason, "DELIVERY_UNCERTAIN")
            request.assert_called_once()
            self.assertNotIn("private", output.getvalue() + reason)


if __name__ == "__main__":
    unittest.main()
