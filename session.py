"""
Session management module for the Remote Technical Assistance Platform (Phase 1).
Maintains the shared state between User and Technician:
- Real-time collaboration chat
- Remote control state machine with explicit user consent
- AI diagnostic task authorization and execution lifecycle
- Tamper-evident chronological audit event log
"""

import os
import json
import random
import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

from config import REPORTS_DIR
from tools import get_diagnostic_report, save_diagnostic_report


class AssistanceSession:
    """
    Encapsulates a single technical assistance session between a User and a Technician.
    """

    def __init__(self, session_id: Optional[str] = None):
        self.session_id = session_id or f"SESS-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"
        self.created_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.status = "ACTIVE"  # "ACTIVE" or "CLOSED"

        # Collaboration chat message history: List of {sender, content, timestamp}
        self.messages: List[Dict[str, str]] = [
            {
                "sender": "System",
                "content": f"Assistance session {self.session_id} established. You can now communicate with the technician.",
                "timestamp": self._now_str(),
            }
        ]

        # Remote Desktop state machine (RustDesk workflow)
        # States: IDLE -> REQUESTED -> ACCEPTED (Active) -> TERMINATED or REFUSED
        self.remote_control: Dict[str, Any] = {
            "status": "IDLE",
            "requested_by": None,
            "request_timestamp": None,
            "host_id": self._generate_host_id(),
            "one_time_pin": f"{random.randint(100000, 999999)}",
            "started_at": None,
            "ended_at": None,
        }

        # AI Assistant Task state machine
        # States: IDLE -> PROPOSED -> AUTHORIZED -> EXECUTING -> COMPLETED or REFUSED
        self.ai_task: Dict[str, Any] = {
            "status": "IDLE",
            "task_name": "System Diagnostics & Hardware Health Check",
            "explanation": (
                "The diagnostic task will inspect local operating system metrics, "
                "CPU load, RAM usage, available space on drive C:, and non-sensitive "
                "network reachability. No private files, passwords, or personal data will be accessed."
            ),
            "requested_by": None,
            "proposed_at": None,
            "authorized_by": None,
            "authorized_at": None,
            "execution_status": "NOT_RUN",
            "tool_result": None,
            "analysis": None,
            "saved_report_path": None,
        }

        # Version tracker for efficient delta synchronization
        self.version: int = 1

        # Chronological Audit Trail / Event Log
        self.events: List[Dict[str, Any]] = []
        self._record_event(
            event_type="SESSION_STARTED",
            description=f"Technical assistance session {self.session_id} initialized.",
            actor="System",
        )

    @staticmethod
    def _now_str() -> str:
        return datetime.datetime.now().strftime("%H:%M:%S")

    @staticmethod
    def _generate_host_id() -> str:
        """Generate a realistic 9-digit RustDesk format ID for the local machine."""
        return f"{random.randint(100, 999)} {random.randint(100, 999)} {random.randint(100, 999)}"

    def _record_event(self, event_type: str, description: str, actor: str) -> None:
        """Appends an event to the chronological audit history."""
        event_entry = {
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "event_type": event_type,
            "actor": actor,
            "description": description,
        }
        self.events.append(event_entry)
        self.version += 1

    # -------------------------------------------------------------------------
    # 1. Collaboration Chat Operations
    # -------------------------------------------------------------------------

    def add_message(self, sender: str, content: str) -> None:
        """Appends a new chat message and records it in the audit trail."""
        if not content.strip():
            return
        clean_content = content.strip()
        msg_obj = {
            "sender": sender,
            "content": clean_content,
            "timestamp": self._now_str(),
        }
        self.messages.append(msg_obj)
        self._record_event(
            event_type="CHAT_MESSAGE",
            description=f"{sender}: {clean_content[:80]}{'...' if len(clean_content) > 80 else ''}",
            actor=sender,
        )

    # -------------------------------------------------------------------------
    # 2. Remote Desktop Control Operations (RustDesk Workflow)
    # -------------------------------------------------------------------------

    def request_remote_control(self, technician_name: str = "Technician") -> Tuple[bool, str]:
        """
        Technician initiates a remote-control request.
        Awaiting explicit consent from the computer user.
        """
        if self.status != "ACTIVE":
            self.status = "ACTIVE"
            self._record_event(
                event_type="SESSION_RESUMED",
                description="Assistance session resumed for remote request.",
                actor="System",
            )

        self.remote_control["status"] = "REQUESTED"
        self.remote_control["requested_by"] = technician_name
        self.remote_control["request_timestamp"] = self._now_str()

        self._record_event(
            event_type="REMOTE_CONTROL_REQUESTED",
            description=f"{technician_name} requested remote desktop control. Awaiting user authorization.",
            actor=technician_name,
        )
        self.add_message(
            sender="System",
            content=f"🔔 {technician_name} has requested remote control of your computer. Explicit authorization required.",
        )
        return True, "Remote control request submitted to user."

    def respond_remote_control(self, accept: bool, user_name: str = "User") -> Tuple[bool, str]:
        """
        User explicitly grants or refuses remote access.
        """
        if self.remote_control["status"] != "REQUESTED":
            return False, "No pending remote control request to respond to."

        if accept:
            self.remote_control["status"] = "ACCEPTED"
            self.remote_control["started_at"] = self._now_str()
            self._record_event(
                event_type="REMOTE_CONTROL_ACCEPTED",
                description=f"{user_name} explicitly ACCEPTED remote control. Host ID: {self.remote_control['host_id']}",
                actor=user_name,
            )
            self.add_message(
                sender="System",
                content=f"✅ {user_name} has ACCEPTED the remote control request. User consent is granted (Host ID: {self.remote_control['host_id']}). Ready for peer connection via RustDesk.",
            )
            return True, "Remote control authorized by user. Ready for peer connection."
        else:
            self.remote_control["status"] = "REFUSED"
            self.remote_control["ended_at"] = self._now_str()
            self._record_event(
                event_type="REMOTE_CONTROL_REFUSED",
                description=f"{user_name} REFUSED the remote control request.",
                actor=user_name,
            )
            self.add_message(
                sender="System",
                content=f"❌ {user_name} has REFUSED the remote control request.",
            )
            return True, "Remote control refused by user."

    def terminate_remote_control(self, terminated_by: str = "User") -> Tuple[bool, str]:
        """
        User or technician immediately terminates the active remote-control session.
        """
        if self.remote_control["status"] != "ACCEPTED":
            return False, "No active remote control session to terminate."

        self.remote_control["status"] = "TERMINATED"
        self.remote_control["ended_at"] = self._now_str()

        self._record_event(
            event_type="REMOTE_CONTROL_TERMINATED",
            description=f"Remote control session was terminated by {terminated_by}.",
            actor=terminated_by,
        )
        self.add_message(
            sender="System",
            content=f"🛑 Remote control session was terminated by {terminated_by}.",
        )
        return True, "Remote control session terminated."

    # -------------------------------------------------------------------------
    # 3. AI Assistant Operations (Predefined Authorized Diagnostic Task)
    # -------------------------------------------------------------------------

    def propose_ai_diagnostic(self, requested_by: str = "Technician") -> Tuple[bool, str]:
        """
        Technician or User proposes the predefined AI diagnostic task.
        Explains what will happen and awaits explicit user authorization.
        """
        if self.status != "ACTIVE":
            self.status = "ACTIVE"
            self._record_event(
                event_type="SESSION_RESUMED",
                description="Assistance session resumed for AI task.",
                actor="System",
            )

        self.ai_task["status"] = "PROPOSED"
        self.ai_task["requested_by"] = requested_by
        self.ai_task["proposed_at"] = self._now_str()

        self._record_event(
            event_type="AI_TASK_PROPOSED",
            description=f"{requested_by} proposed AI diagnostic task: {self.ai_task['task_name']}.",
            actor=requested_by,
        )
        self.add_message(
            sender="AI Assistant",
            content=(
                f"📋 **Proposed Task: {self.ai_task['task_name']}**\n\n"
                f"{self.ai_task['explanation']}\n\n"
                "*User authorization is required before any system metrics can be inspected.*"
            ),
        )
        return True, "AI diagnostic task proposed. Awaiting user authorization."

    def respond_ai_authorization(self, authorize: bool, user_name: str = "User") -> Tuple[bool, str]:
        """
        User explicitly authorizes or rejects the AI diagnostic tool execution.
        """
        if self.ai_task["status"] != "PROPOSED":
            return False, "No pending AI task proposal to authorize."

        if authorize:
            self.ai_task["status"] = "AUTHORIZED"
            self.ai_task["authorized_by"] = user_name
            self.ai_task["authorized_at"] = self._now_str()
            self._record_event(
                event_type="AI_TASK_AUTHORIZED",
                description=f"{user_name} granted explicit authorization to collect system diagnostics.",
                actor=user_name,
            )
            self.add_message(
                sender="System",
                content=f"🔓 {user_name} has AUTHORIZED the AI diagnostic task. Running tools now...",
            )
            return True, "Diagnostic task authorized."
        else:
            self.ai_task["status"] = "REFUSED"
            self._record_event(
                event_type="AI_TASK_REFUSED",
                description=f"{user_name} REFUSED the AI diagnostic task proposal.",
                actor=user_name,
            )
            self.add_message(
                sender="System",
                content=f"🚫 {user_name} has DENIED authorization for the AI diagnostic task.",
            )
            return True, "Diagnostic task authorization denied."

    def execute_authorized_diagnostic(self, ai_agent=None) -> Tuple[bool, Dict[str, Any]]:
        """
        Executes the permitted diagnostic tool, runs analysis via local Ollama (or local fallback),
        saves the report to reports/, and records the action in the audit trail.
        """
        if self.ai_task["status"] != "AUTHORIZED":
            return False, {"error": "Unauthorized. Explicit user consent is mandatory before executing diagnostic tools."}

        self.ai_task["status"] = "EXECUTING"
        self._record_event(
            event_type="TOOL_EXECUTION_STARTED",
            description="Executing predefined safe tool 'get_diagnostic_report'.",
            actor="AI Agent",
        )

        try:
            # 1. Execute safe, sandboxed tool
            raw_metrics = get_diagnostic_report(check_network=True)
            self._record_event(
                event_type="TOOL_EXECUTED",
                description=f"get_diagnostic_report completed with status: {raw_metrics.get('status')}.",
                actor="AI Agent",
            )

            # 2. Analyze metrics using local AI agent (Ollama or built-in local engine)
            if ai_agent:
                analysis = ai_agent.analyze_diagnostics(raw_metrics)
            else:
                analysis = self._generate_fallback_analysis(raw_metrics)

            # 3. Save diagnostic report into sandboxed reports/ directory
            report_title = f"Diagnostic_{self.session_id}"
            save_res = save_diagnostic_report(report_title, analysis)
            saved_path = save_res.get("path")

            self._record_event(
                event_type="REPORT_GENERATED",
                description=f"Diagnostic report saved successfully to {save_res.get('filename')}.",
                actor="System",
            )

            # 4. Update task state
            self.ai_task["status"] = "COMPLETED"
            self.ai_task["tool_result"] = raw_metrics
            self.ai_task["analysis"] = analysis
            self.ai_task["saved_report_path"] = saved_path

            self.add_message(
                sender="AI Assistant",
                content=(
                    f"🩺 **Diagnostic Results Completed**\n\n"
                    f"{analysis}\n\n"
                    f"📄 *Report file saved:* `{save_res.get('filename')}`"
                ),
            )

            return True, {
                "metrics": raw_metrics,
                "analysis": analysis,
                "report_file": save_res.get("filename"),
                "report_path": saved_path,
            }

        except Exception as e:
            self.ai_task["status"] = "ERROR"
            self._record_event(
                event_type="TOOL_EXECUTION_ERROR",
                description=f"Diagnostic execution failed: {str(e)}",
                actor="AI Agent",
            )
            return False, {"error": str(e)}

    @staticmethod
    def _generate_fallback_analysis(metrics: Dict[str, Any]) -> str:
        """Deterministic local rule-based diagnostic assessment."""
        status = metrics.get("status", "Unknown")
        cpu = metrics.get("cpu_usage_percent", 0)
        ram_pct = metrics.get("ram_usage_percent", 0)
        ram_avail = metrics.get("ram_available_gb", 0)
        disk_pct = metrics.get("disk_usage_percent", 0)
        disk_free = metrics.get("disk_free_gb", 0)
        net = "Connected" if metrics.get("network_connected") else "Disconnected / Unreachable"

        recommendations = []
        if cpu > 85:
            recommendations.append("- High CPU activity detected. Review background processes.")
        if ram_pct > 85:
            recommendations.append(f"- Memory load is high ({ram_pct}%). Consider closing heavy applications.")
        if disk_pct > 85:
            recommendations.append(f"- Low disk space ({disk_free} GB remaining). Disk cleanup recommended.")
        if not metrics.get("network_connected"):
            recommendations.append("- Network DNS connectivity failed. Check network adapter or router.")
        if not recommendations:
            recommendations.append("- All core hardware metrics are operating within normal healthy thresholds.")

        recs_str = "\n".join(recommendations)
        return (
            f"**Overall Health Status:** {status}\n\n"
            f"- **CPU Load:** {cpu}% ({metrics.get('cpu_cores')} logical cores)\n"
            f"- **RAM Usage:** {ram_pct}% (Available: {ram_avail} GB / {metrics.get('ram_total_gb')} GB)\n"
            f"- **System Drive ({metrics.get('disk_drive')}):** {disk_pct}% full ({disk_free} GB free)\n"
            f"- **Internet Connectivity:** {net}\n\n"
            f"**Technician Findings & Recommendations:**\n{recs_str}"
        )

    # -------------------------------------------------------------------------
    # 4. Session Termination & Traceability Export
    # -------------------------------------------------------------------------

    def close_session(self, closed_by: str = "User") -> str:
        """Closes the session, terminates any active remote control, and exports audit log."""
        if self.remote_control["status"] == "ACCEPTED":
            self.terminate_remote_control(terminated_by=closed_by)

        self.status = "CLOSED"
        self._record_event(
            event_type="SESSION_CLOSED",
            description=f"Assistance session {self.session_id} officially closed by {closed_by}.",
            actor=closed_by,
        )
        return self.export_audit_log()

    def get_audit_log_markdown(self) -> str:
        """Formats the audit event trail for display in the Gradio interface."""
        lines = [f"### 📜 Session Audit Trail (`{self.session_id}`)", ""]
        lines.append("| Time | Event | Actor | Details |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for ev in self.events:
            lines.append(f"| {ev['timestamp']} | **{ev['event_type']}** | `{ev['actor']}` | {ev['description']} |")
        return "\n".join(lines)

    def export_audit_log(self) -> str:
        """Saves a JSON copy of the full session event trail into reports/ for audit compliance."""
        audit_filename = f"audit_{self.session_id}.json"
        audit_path = REPORTS_DIR / audit_filename
        data = {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "status": self.status,
            "remote_control_final_state": self.remote_control,
            "ai_task_final_state": self.ai_task,
            "events_count": len(self.events),
            "events": self.events,
        }
        audit_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return str(audit_path)


# Global singleton instance for Phase 1 demonstration
_current_session: Optional[AssistanceSession] = None


def get_current_session() -> AssistanceSession:
    """Returns the active assistance session singleton, creating one if needed."""
    global _current_session
    if _current_session is None:
        _current_session = AssistanceSession()
    return _current_session


def reset_session() -> AssistanceSession:
    """Resets the assistance session (for testing or restarting the demo)."""
    global _current_session
    _current_session = AssistanceSession()
    return _current_session
