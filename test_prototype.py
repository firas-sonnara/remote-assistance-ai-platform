"""
Automated Verification Suite for Remote Technical Assistance Platform (Phase 1).
Tests all 12 minimum requirements specified in the approved Cahier des Charges:
1. Application startup and graph initialization
2. User and Technician collaboration chat exchange
3. Remote control request lifecycle
4. Explicit consent, refusal, and termination
5. No false active remote session claims
6. Real system information & hardware metric collection
7. Blocking of unauthorized AI tool execution
8. Authorized AI diagnostic execution and report saving
9. Path traversal and sanitization security
10. Missing Ollama server graceful degradation / fallback
11. Session audit trail and JSON export
12. End-to-end integrated assistance workflow scenario
"""

import os
import sys
import json
import unittest
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import config
from session import AssistanceSession, reset_session
from agent import LocalDiagnosticAgent
from tools import (
    get_system_info,
    get_diagnostic_report,
    save_diagnostic_report,
    find_rustdesk_executable,
    launch_rustdesk_app,
)
from app import create_app


class TestPhase1AssistancePlatform(unittest.TestCase):

    def setUp(self):
        self.session = reset_session()
        self.agent = LocalDiagnosticAgent()

    def test_01_application_startup_and_imports(self):
        """Req 1: Verify imports and Gradio application graph creation."""
        import gradio
        import psutil
        import httpx
        import dotenv
        self.assertIsNotNone(gradio)
        self.assertIsNotNone(psutil)
        self.assertIsNotNone(httpx)
        self.assertIsNotNone(dotenv)

        demo = create_app()
        self.assertIsNotNone(demo)

    def test_02_user_technician_chat_exchange(self):
        """Req 2: Verify real chat exchange between User and Technician."""
        self.session.add_message("User", "Hello, my computer is freezing constantly.")
        self.session.add_message("Technician", "Hello! I am ready to inspect your system.")

        messages = self.session.messages
        # First message is System greeting, 2nd is User, 3rd is Technician
        self.assertGreaterEqual(len(messages), 3)
        self.assertEqual(messages[1]["sender"], "User")
        self.assertEqual(messages[1]["content"], "Hello, my computer is freezing constantly.")
        self.assertEqual(messages[2]["sender"], "Technician")
        self.assertEqual(messages[2]["content"], "Hello! I am ready to inspect your system.")

        # Verify chat logged in audit trail
        audit_types = [ev["event_type"] for ev in self.session.events]
        self.assertIn("CHAT_MESSAGE", audit_types)

    def test_03_remote_control_request(self):
        """Req 3: Verify technician can request remote control."""
        self.assertEqual(self.session.remote_control["status"], "IDLE")
        success, msg = self.session.request_remote_control(technician_name="Technician")
        self.assertTrue(success)
        self.assertEqual(self.session.remote_control["status"], "REQUESTED")
        self.assertEqual(self.session.remote_control["requested_by"], "Technician")

    def test_04_remote_control_consent_and_termination(self):
        """Req 4: Verify user explicit consent, refusal, and termination."""
        # Test Acceptance & Termination
        self.session.request_remote_control(technician_name="Technician")
        success, msg = self.session.respond_remote_control(accept=True, user_name="User")
        self.assertTrue(success)
        self.assertEqual(self.session.remote_control["status"], "ACCEPTED")
        self.assertIsNotNone(self.session.remote_control["started_at"])

        term_ok, term_msg = self.session.terminate_remote_control(terminated_by="User")
        self.assertTrue(term_ok)
        self.assertEqual(self.session.remote_control["status"], "TERMINATED")
        self.assertIsNotNone(self.session.remote_control["ended_at"])

        # Test Refusal on new session
        sess2 = AssistanceSession("TEST-REFUSE")
        sess2.request_remote_control("Technician")
        ref_ok, ref_msg = sess2.respond_remote_control(accept=False, user_name="User")
        self.assertTrue(ref_ok)
        self.assertEqual(sess2.remote_control["status"], "REFUSED")

    def test_05_no_false_remote_session_claim(self):
        """Req 5: App must not claim remote session is active without explicit user consent."""
        self.assertEqual(self.session.remote_control["status"], "IDLE")
        self.assertNotEqual(self.session.remote_control["status"], "ACCEPTED")

        # Even after request, status must be REQUESTED, not ACCEPTED
        self.session.request_remote_control("Technician")
        self.assertEqual(self.session.remote_control["status"], "REQUESTED")
        self.assertNotEqual(self.session.remote_control["status"], "ACCEPTED")

    def test_06_ai_diagnostic_tool_real_metrics(self):
        """Req 6: Predefined diagnostic tool collects real system metrics."""
        metrics = get_diagnostic_report(check_network=False)
        self.assertIsInstance(metrics, dict)
        self.assertIn("cpu_usage_percent", metrics)
        self.assertIn("ram_total_gb", metrics)
        self.assertIn("disk_total_gb", metrics)
        self.assertGreater(metrics["ram_total_gb"], 0)
        self.assertGreater(metrics["disk_total_gb"], 0)

    def test_07_unauthorized_ai_execution_blocked(self):
        """Req 7: Unauthorized AI tool execution is strictly blocked."""
        # Attempt to run diagnostic without user authorization
        self.assertEqual(self.session.ai_task["status"], "IDLE")
        success, result = self.session.execute_authorized_diagnostic(ai_agent=self.agent)
        self.assertFalse(success)
        self.assertIn("Unauthorized", result.get("error", ""))

        # Propose without authorization still blocks execution
        self.session.propose_ai_diagnostic("Technician")
        self.assertEqual(self.session.ai_task["status"], "PROPOSED")
        success2, result2 = self.session.execute_authorized_diagnostic(ai_agent=self.agent)
        self.assertFalse(success2)
        self.assertIn("Unauthorized", result2.get("error", ""))

    def test_08_authorized_ai_execution_and_report_saving(self):
        """Req 8: Authorized diagnostic task runs and saves report into reports/."""
        self.session.propose_ai_diagnostic("Technician")
        auth_ok, auth_msg = self.session.respond_ai_authorization(authorize=True, user_name="User")
        self.assertTrue(auth_ok)
        self.assertEqual(self.session.ai_task["status"], "AUTHORIZED")

        exec_ok, res = self.session.execute_authorized_diagnostic(ai_agent=self.agent)
        self.assertTrue(exec_ok)
        self.assertEqual(self.session.ai_task["status"], "COMPLETED")
        self.assertIn("report_path", res)

        report_file = Path(res["report_path"])
        self.assertTrue(report_file.is_file())
        self.assertTrue(str(report_file).startswith(str(config.REPORTS_DIR)))
        # Clean up
        report_file.unlink(missing_ok=True)

    def test_09_path_traversal_sanitization(self):
        """Req 9: Path traversal and invalid file paths are rejected."""
        malicious_title = "../../../malicious_file"
        res = save_diagnostic_report(malicious_title, "Protected test content")
        self.assertTrue(res.get("success"))
        created_file = Path(res["path"])
        self.assertEqual(created_file.parent, config.REPORTS_DIR)
        created_file.unlink(missing_ok=True)

    def test_10_missing_ollama_graceful_handling(self):
        """Req 10: Missing Ollama produces clear status and uses local rule-based engine."""
        # Using dummy offline port
        dummy_agent = LocalDiagnosticAgent(base_url="http://localhost:99999")
        is_ok, msg, models = dummy_agent.get_status()
        self.assertFalse(is_ok)
        self.assertIn("not running", msg)

        # Analysis still executes successfully using the local rule-based fallback
        metrics = {"cpu_usage_percent": 12.5, "ram_usage_percent": 45.0, "status": "Healthy"}
        analysis = dummy_agent.analyze_diagnostics(metrics)
        self.assertIsInstance(analysis, str)
        self.assertIn("Technical Diagnostic Evaluation", analysis)

    def test_11_session_audit_trail_and_export(self):
        """Req 11: Session records all relevant events and exports audit JSON."""
        self.session.add_message("User", "Issue reported")
        self.session.request_remote_control("Technician")
        self.session.respond_remote_control(True, "User")
        self.session.propose_ai_diagnostic("Technician")
        self.session.respond_ai_authorization(True, "User")
        self.session.execute_authorized_diagnostic(ai_agent=self.agent)
        self.session.terminate_remote_control("User")
        audit_path_str = self.session.close_session("User")

        audit_file = Path(audit_path_str)
        self.assertTrue(audit_file.is_file())

        with open(audit_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.assertEqual(data["session_id"], self.session.session_id)
        self.assertEqual(data["status"], "CLOSED")
        self.assertGreater(data["events_count"], 5)

        # Clean up exported audit file
        audit_file.unlink(missing_ok=True)

    def test_12_complete_demonstration_workflow(self):
        """Req 12: Complete 9-step demonstration scenario works end-to-end."""
        sess = AssistanceSession("DEMO-RUN")

        # 1. User reports problem
        sess.add_message("User", "Computer is slow")
        # 2. Technician responds
        sess.add_message("Technician", "Checking now")
        # 3. Technician requests remote control
        sess.request_remote_control("Technician")
        # 4. User accepts
        sess.respond_remote_control(True, "User")
        self.assertEqual(sess.remote_control["status"], "ACCEPTED")
        # 5. Technician proposes AI diagnostic
        sess.propose_ai_diagnostic("Technician")
        # 6. User authorizes AI diagnostic
        sess.respond_ai_authorization(True, "User")
        # 7. AI tool runs
        ok, res = sess.execute_authorized_diagnostic(ai_agent=self.agent)
        self.assertTrue(ok)
        self.assertEqual(sess.ai_task["status"], "COMPLETED")
        # 8. User terminates remote control
        sess.terminate_remote_control("User")
        self.assertEqual(sess.remote_control["status"], "TERMINATED")
        # 9. Session summary / close
        audit_path = sess.close_session("User")
        self.assertTrue(Path(audit_path).is_file())
        Path(audit_path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
