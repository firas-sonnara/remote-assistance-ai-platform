"""
Main Application for Remote Technical Assistance Platform (Phase 1 Prototype).
Implements the integrated technical assistance workflow matching the approved specification:
1. Collaboration chat between User and Technician
2. Remote computer control workflow with explicit user consent and RustDesk integration
3. Predefined, authorized AI diagnostic task (local Ollama with local engine fallback)
4. Comprehensive chronological session audit trail and traceability
"""

import os
import json
import webbrowser
from pathlib import Path
from typing import List, Tuple, Dict, Any

import gradio as gr
from session import get_current_session, reset_session
from agent import LocalDiagnosticAgent
from tools import launch_rustdesk_app, find_rustdesk_executable, is_rustdesk_running
import config

# Initialize local AI agent
ai_agent = LocalDiagnosticAgent()


def format_chat_display(messages: List[Dict[str, str]]) -> str:
    """Formats chat messages into clean GitHub-flavored markdown."""
    if not messages:
        return "*No messages in this session yet.*"

    formatted_lines = []
    for msg in messages:
        sender = msg.get("sender", "Unknown")
        content = msg.get("content", "")
        timestamp = msg.get("timestamp", "")

        if sender == "User":
            badge = "👤 **User**"
            box_style = f"> {badge} *({timestamp})*:\n> {content}\n"
        elif sender == "Technician":
            badge = "🛠️ **Technician**"
            box_style = f"> {badge} *({timestamp})*:\n> {content}\n"
        elif sender == "AI Assistant":
            badge = "🤖 **AI Assistant**"
            box_style = f"> {badge} *({timestamp})*:\n> {content}\n"
        else:
            badge = "ℹ️ **System**"
            box_style = f"*{badge} ({timestamp}): {content}*\n"

        formatted_lines.append(box_style)

    return "\n".join(formatted_lines)


def get_remote_status_display(session) -> str:
    """Generates markdown display for remote desktop state."""
    state = session.remote_control["status"]
    host_id = session.remote_control["host_id"]
    pin = session.remote_control["one_time_pin"]

    if state == "IDLE":
        return "⚪ **Status:** `IDLE` — No remote control session requested."
    elif state == "REQUESTED":
        req_by = session.remote_control.get("requested_by", "Technician")
        return (
            f"🟡 **Status:** `AWAITING AUTHORIZATION`\n\n"
            f"🔔 **{req_by}** has requested remote control of this computer.\n"
            f"**Explicit user consent is required before any connection can be established.**"
        )
    elif state == "ACCEPTED":
        started = session.remote_control.get("started_at", "")
        rd_running = is_rustdesk_running()
        proc_badge = "🟢 **RustDesk Process:** `RUNNING` (Ready for incoming peer connection)" if rd_running else "🟠 **RustDesk Process:** `NOT RUNNING` (Click 'Open RustDesk App' to launch)"
        return (
            f"🟢 **Status:** `USER CONSENT GRANTED` *(Awaiting Peer Connection)*\n\n"
            f"✅ **Consent:** The user has explicitly authorized remote control access at {started}.\n"
            f"- **Host RustDesk ID:** `{host_id}`\n"
            f"- **One-Time Session PIN:** `{pin}`\n"
            f"- {proc_badge}\n\n"
            f"⚠️ **Important Distinction:** Explicit user consent has been granted, but the computer is **not yet under active control**. "
            f"Actual desktop control only occurs when the technician opens RustDesk, enters the Host ID, and establishes the peer-to-peer stream."
        )
    elif state == "REFUSED":
        return "❌ **Status:** `REFUSED` — The user explicitly denied the remote control request."
    elif state == "TERMINATED":
        ended = session.remote_control.get("ended_at", "")
        return f"⏹️ **Status:** `TERMINATED` — Remote control session was closed at {ended}."
    return f"Status: `{state}`"



def get_ai_status_display(session) -> str:
    """Generates markdown display for AI diagnostic task state."""
    task = session.ai_task
    state = task["status"]

    if state == "IDLE":
        return "⚪ **AI Task:** `IDLE` — No diagnostic task requested."
    elif state == "PROPOSED":
        return (
            f"📋 **AI Task Proposed:** `{task['task_name']}`\n\n"
            f"{task['explanation']}\n\n"
            f"⚠️ **Awaiting explicit user authorization before accessing hardware metrics.**"
        )
    elif state == "AUTHORIZED":
        return f"🔓 **Status:** `AUTHORIZED by {task['authorized_by']}` — Executing diagnostic tools..."
    elif state == "REFUSED":
        return "🚫 **Status:** `REFUSED` — The user denied authorization for the diagnostic task."
    elif state == "COMPLETED":
        report_file = Path(task.get("saved_report_path", "")).name if task.get("saved_report_path") else "N/A"
        return (
            f"✅ **Diagnostic Task Completed Successfully**\n\n"
            f"{task.get('analysis', '')}\n\n"
            f"📄 **Report Saved:** `{report_file}` (Stored safely in `reports/`)"
        )
    elif state == "ERROR":
        return "❌ **Status:** `ERROR` — Diagnostic task encountered a failure."
    return f"Status: `{state}`"


# Event Handlers
def handle_send_message(sender_role: str, message_text: str):
    """Sends a chat message from either User or Technician."""
    session = get_current_session()
    clean_sender = "User" if "User" in sender_role else "Technician"
    if message_text and message_text.strip():
        session.add_message(sender=clean_sender, content=message_text)
    return (
        "",
        format_chat_display(session.messages),
        session.get_audit_log_markdown(),
    )


def handle_request_remote(sender_role: str):
    """Technician requests remote control."""
    session = get_current_session()
    technician_name = "Technician" if "Technician" in sender_role else "User"
    session.request_remote_control(technician_name=technician_name)
    return (
        format_chat_display(session.messages),
        get_remote_status_display(session),
        session.get_audit_log_markdown(),
    )


def handle_consent_remote(accept: bool, sender_role: str):
    """User accepts or refuses remote control."""
    session = get_current_session()
    user_name = "User" if "User" in sender_role else "User"
    session.respond_remote_control(accept=accept, user_name=user_name)
    if accept:
        launch_rustdesk_app()
    return (
        format_chat_display(session.messages),
        get_remote_status_display(session),
        session.get_audit_log_markdown(),
    )


def handle_terminate_remote(sender_role: str):
    """Terminates active remote control session."""
    session = get_current_session()
    actor = "User" if "User" in sender_role else "Technician"
    session.terminate_remote_control(terminated_by=actor)
    return (
        format_chat_display(session.messages),
        get_remote_status_display(session),
        session.get_audit_log_markdown(),
    )


def handle_launch_rustdesk():
    """Attempts to launch local RustDesk or opens download page."""
    success, msg = launch_rustdesk_app()
    return f"ℹ️ {msg}"


def handle_propose_ai_task(sender_role: str):
    """Proposes the authorized AI diagnostic task."""
    session = get_current_session()
    requester = "Technician" if "Technician" in sender_role else "User"
    session.propose_ai_diagnostic(requested_by=requester)
    return (
        format_chat_display(session.messages),
        get_ai_status_display(session),
        session.get_audit_log_markdown(),
    )


def handle_authorize_ai_task(authorize: bool, sender_role: str):
    """User authorizes or rejects the AI diagnostic task."""
    session = get_current_session()
    user_name = "User" if "User" in sender_role else "User"
    session.respond_ai_authorization(authorize=authorize, user_name=user_name)

    # If authorized, automatically execute through the controlled interface
    if authorize:
        session.execute_authorized_diagnostic(ai_agent=ai_agent)

    return (
        format_chat_display(session.messages),
        get_ai_status_display(session),
        session.get_audit_log_markdown(),
    )


def handle_close_session(sender_role: str):
    """Closes session and saves audit report."""
    session = get_current_session()
    actor = "User" if "User" in sender_role else "Technician"
    audit_file = session.close_session(closed_by=actor)
    return (
        format_chat_display(session.messages),
        get_remote_status_display(session),
        get_ai_status_display(session),
        session.get_audit_log_markdown(),
        f"✅ Session officially closed. Full audit log exported to: `{audit_file}`",
    )


def handle_reset_session():
    """Resets the assistance session for a fresh demonstration run."""
    session = reset_session()
    return (
        format_chat_display(session.messages),
        get_remote_status_display(session),
        get_ai_status_display(session),
        session.get_audit_log_markdown(),
        f"🔄 New session `{session.session_id}` initialized.",
    )


def handle_clear_all_history_and_logs():
    """
    Purges all saved markdown reports and exported audit files from reports/
    and resets the assistance session to a completely clean state.
    """
    deleted_count = 0
    for item in config.REPORTS_DIR.iterdir():
        if item.is_file() and item.name != ".gitkeep":
            try:
                item.unlink(missing_ok=True)
                deleted_count += 1
            except Exception:
                pass

    session = reset_session()
    return (
        format_chat_display(session.messages),
        get_remote_status_display(session),
        get_ai_status_display(session),
        session.get_audit_log_markdown(),
        f"🗑️ Successfully deleted {deleted_count} report & audit file(s) from disk. Session `{session.session_id}` is completely clean.",
    )



def handle_quick_demo_step(step_number: int):
    """
    Executes a predefined demonstration step cleanly and reliably,
    updating the active role perspective and guiding the user through the 7-step scenario.
    """
    session = get_current_session()

    if step_number == 1:
        # Step 1 restarts cleanly from a fresh session every time
        session = reset_session()
        role = "👤 User (Client Computer)"
        msg = "Hello, my computer has been running very slowly and the fan is constantly spinning loudly."
        session.add_message("User", msg)
        feedback = "🎬 **Step 1 of 7 executed:** User reported the issue in chat. Perspective set to User. 👉 Next: Click 2️⃣ for Technician to reply."

    elif step_number == 2:
        role = "🛠️ Technician (Support Specialist)"
        msg = "Hello! I am ready to assist you. I will first request remote desktop access to inspect your machine."
        session.add_message("Technician", msg)
        feedback = "🎬 **Step 2 of 7 executed:** Technician replied in chat. Perspective switched to Technician. 👉 Next: Click 3️⃣ to request remote access."

    elif step_number == 3:
        role = "🛠️ Technician (Support Specialist)"
        session.request_remote_control(technician_name="Technician")
        feedback = "🎬 **Step 3 of 7 executed:** Remote control requested by Technician. Awaiting user consent. 👉 Next: Click 4️⃣ for User to accept."

    elif step_number == 4:
        role = "👤 User (Client Computer)"
        if session.remote_control["status"] != "REQUESTED":
            session.request_remote_control(technician_name="Technician")
        session.respond_remote_control(accept=True, user_name="User")
        launch_rustdesk_app()
        feedback = "🎬 **Step 4 of 7 executed:** User accepted remote access! Host ID unlocked and RustDesk launched. 👉 Next: Click 5️⃣ to propose AI diagnostic."

    elif step_number == 5:
        role = "🛠️ Technician (Support Specialist)"
        session.propose_ai_diagnostic(requested_by="Technician")
        feedback = "🎬 **Step 5 of 7 executed:** AI diagnostic proposed by Technician. Task explanation posted. 👉 Next: Click 6️⃣ for User to authorize & run."

    elif step_number == 6:
        role = "👤 User (Client Computer)"
        if session.ai_task["status"] != "PROPOSED":
            session.propose_ai_diagnostic(requested_by="Technician")
        session.respond_ai_authorization(authorize=True, user_name="User")
        session.execute_authorized_diagnostic(ai_agent=ai_agent)
        feedback = "🎬 **Step 6 of 7 executed:** Diagnostic completed! Health metrics evaluated and report saved. 👉 Next: Click 7️⃣ to terminate & close session."

    elif step_number == 7:
        role = "👤 User (Client Computer)"
        session.terminate_remote_control(terminated_by="User")
        audit_file = session.close_session(closed_by="User")
        report_name = Path(audit_file).name if audit_file else "audit.json"
        feedback = f"🎬 **Step 7 of 7 executed:** Remote control ended and full audit trail exported to `{report_name}`! You can click 1️⃣ anytime to restart."

    else:
        role = "👤 User (Client Computer)"
        feedback = ""

    return (
        role,
        "",  # clear chat input
        format_chat_display(session.messages),
        get_remote_status_display(session),
        get_ai_status_display(session),
        session.get_audit_log_markdown(),
        feedback,
    )


def sync_session_display(sync_state: Tuple[str, int, bool]):
    """
    Called periodically by gr.Timer to automatically synchronize the chat,
    remote control status, AI task state, and audit trail across all connected devices and tabs.
    Uses version tracking and gr.skip() to avoid unnecessary DOM repaints and visual flickering.
    """
    session = get_current_session()
    rd_running = is_rustdesk_running() if session.remote_control["status"] == "ACCEPTED" else False
    current_key = (session.session_id, session.version, rd_running)

    if sync_state == current_key:
        return gr.skip(), gr.skip(), gr.skip(), gr.skip(), sync_state

    return (
        format_chat_display(session.messages),
        get_remote_status_display(session),
        get_ai_status_display(session),
        session.get_audit_log_markdown(),
        current_key,
    )


def create_app() -> gr.Blocks:
    session = get_current_session()
    ollama_ok, ollama_msg, models = ai_agent.get_status()
    rustdesk_installed = find_rustdesk_executable() is not None

    with gr.Blocks(title="Remote Technical Assistance Platform (Phase 1)") as demo:
        # Periodic auto-sync timer for multi-device / multi-tab live synchronization (1.5 seconds)
        sync_timer = gr.Timer(value=1.5)
        client_sync_state = gr.State(value=("", -1, False))

        gr.Markdown(
            """
            # 🛡️ Remote Technical Assistance Platform — Phase 1 Demonstration
            **Compliant with Approved Cahier des Charges:** *Plateforme de contrôle à distance intégrant des modules de collaboration et assistance IA.*
            """
        )

        with gr.Row():
            ai_badge = f"🟢 Local AI: Ollama Online ({len(models)} models)" if ollama_ok else "🟠 Local AI: Built-in Rule Engine (Ollama offline)"
            rd_badge = "🟢 RustDesk: Detected Locally" if rustdesk_installed else "🟠 RustDesk: Not Installed (External Launcher/Download Ready)"
            gr.Markdown(f"**Session:** `{session.session_id}` | **Status:** `ACTIVE` | {ai_badge} | {rd_badge}")

        # Role Selector Bar
        with gr.Row():
            role_selector = gr.Radio(
                choices=["👤 User (Client Computer)", "🛠️ Technician (Support Specialist)"],
                value="👤 User (Client Computer)",
                label="Demonstration View / Active Role",
                info="Switch perspective to simulate real collaboration between User and Technician.",
            )

        # Quick Demonstration Scenario Stepper
        with gr.Accordion("🎬 Quick Demonstration Scenario Stepper (Click to execute each step in order)", open=False):
            gr.Markdown("*Demonstrates the complete end-to-end assistance scenario required by Phase 1:*")
            with gr.Row():
                s1 = gr.Button("1️⃣ User Reports Issue", size="sm")
                s2 = gr.Button("2️⃣ Technician Replies", size="sm")
                s3 = gr.Button("3️⃣ Request Remote Control", size="sm")
                s4 = gr.Button("4️⃣ User Accepts Remote", size="sm")
                s5 = gr.Button("5️⃣ Propose AI Diagnostic", size="sm")
                s6 = gr.Button("6️⃣ Authorize & Run Diagnostic", size="sm")
                s7 = gr.Button("7️⃣ Terminate & Close Session", size="sm")

        # Main Workspace: 2-Column Split Layout
        with gr.Row():
            # Left Column: Collaboration Chat (User <-> Technician)
            with gr.Column(scale=3):
                gr.Markdown("### 💬 Collaboration Chat (User & Technician)")
                chat_box = gr.Markdown(value=format_chat_display(session.messages))

                with gr.Row():
                    chat_input = gr.Textbox(
                        placeholder="Type a message as the selected role...",
                        label="Message Input",
                        scale=4,
                        lines=1,
                    )
                    send_btn = gr.Button("Send Message", variant="primary", scale=1)

                with gr.Accordion("💬 Quick-Fill Message Templates (Click to load into message box)", open=True):
                    gr.Markdown("*Click any template to load the message into the input box above, then click Send:*")
                    with gr.Row():
                        t_user1 = gr.Button("👤 'My PC is freezing and overheating'", size="sm")
                        t_user2 = gr.Button("👤 'My RustDesk ID is 409 409 819'", size="sm")
                    with gr.Row():
                        t_tech1 = gr.Button("🛠️ 'Ready to inspect your machine'", size="sm")
                        t_tech2 = gr.Button("🛠️ 'Requesting remote access now'", size="sm")

            # Right Column: Workflow Controls (Remote Control & AI Assistant)
            with gr.Column(scale=3):
                # 1. Remote Desktop Control Card
                gr.Markdown("### 🖥️ Remote Computer Control (RustDesk Workflow)")
                remote_status_box = gr.Markdown(value=get_remote_status_display(session))

                with gr.Row():
                    req_remote_btn = gr.Button("📡 Technician: Request Remote Control", variant="secondary")

                with gr.Row():
                    accept_remote_btn = gr.Button("✅ User: Accept Remote Control", variant="primary")
                    refuse_remote_btn = gr.Button("❌ User: Refuse Remote Control", variant="stop")

                with gr.Row():
                    term_remote_btn = gr.Button("🛑 Terminate Remote Control", variant="stop")
                    launch_rd_btn = gr.Button("🚀 Open RustDesk App", variant="secondary")

                rd_feedback = gr.Markdown()

                with gr.Accordion("📖 RustDesk Connection Guide & Transparency", open=False):
                    gr.Markdown(
                        """
                        **How Remote Control Operates in Phase 1:**
                        1. **Technician Request:** Technician clicks *Request Remote Control*.
                        2. **Explicit User Consent:** Local user must explicitly click *Accept* before connection credentials appear.
                        3. **RustDesk Protocol:** RustDesk runs as an external, encrypted peer-to-peer desktop client.
                        4. **Connection:** Technician enters the Host ID in their RustDesk application.
                        5. **Termination:** The user retains full control and can terminate the session at any moment.
                        *Note: Remote control is provided via RustDesk; passwords are never captured or saved.*
                        """
                    )

                gr.Markdown("---")

                # 2. Predefined AI Technical Diagnostic Card
                gr.Markdown("### 🤖 Predefined AI Assistant (Authorized Task)")
                ai_status_box = gr.Markdown(value=get_ai_status_display(session))

                with gr.Row():
                    propose_ai_btn = gr.Button("📋 Request AI System Diagnostic", variant="secondary")

                with gr.Row():
                    auth_ai_btn = gr.Button("🔓 User: Authorize Diagnostic", variant="primary")
                    deny_ai_btn = gr.Button("🚫 User: Deny Authorization", variant="stop")

                with gr.Accordion("ℹ️ AI Task Explanation & Privacy Notice", open=False):
                    gr.Markdown(ai_agent.get_task_explanation())

        # Session Action Bar
        with gr.Row():
            close_sess_btn = gr.Button("🔒 Close Assistance Session & Export Audit Trail", variant="secondary")
            reset_sess_btn = gr.Button("🔄 Reset Demonstration Session", variant="secondary")
            clear_disk_btn = gr.Button("🗑️ Clear All History & Saved Reports", variant="stop")

        session_feedback = gr.Markdown()

        # Audit Trail Accordion
        with gr.Accordion("📜 Complete Session Audit Trail & Traceability (Chronological Log)", open=True):
            audit_box = gr.Markdown(value=session.get_audit_log_markdown())

        # Wire Chat Events
        send_btn.click(
            handle_send_message,
            inputs=[role_selector, chat_input],
            outputs=[chat_input, chat_box, audit_box],
        )
        chat_input.submit(
            handle_send_message,
            inputs=[role_selector, chat_input],
            outputs=[chat_input, chat_box, audit_box],
        )

        # Wire Remote Control Events
        req_remote_btn.click(
            handle_request_remote,
            inputs=[role_selector],
            outputs=[chat_box, remote_status_box, audit_box],
        )
        accept_remote_btn.click(
            lambda role: handle_consent_remote(True, role),
            inputs=[role_selector],
            outputs=[chat_box, remote_status_box, audit_box],
        )
        refuse_remote_btn.click(
            lambda role: handle_consent_remote(False, role),
            inputs=[role_selector],
            outputs=[chat_box, remote_status_box, audit_box],
        )
        term_remote_btn.click(
            handle_terminate_remote,
            inputs=[role_selector],
            outputs=[chat_box, remote_status_box, audit_box],
        )
        launch_rd_btn.click(
            handle_launch_rustdesk,
            outputs=[rd_feedback],
        )

        # Wire AI Diagnostic Events
        propose_ai_btn.click(
            handle_propose_ai_task,
            inputs=[role_selector],
            outputs=[chat_box, ai_status_box, audit_box],
        )
        auth_ai_btn.click(
            lambda role: handle_authorize_ai_task(True, role),
            inputs=[role_selector],
            outputs=[chat_box, ai_status_box, audit_box],
        )
        deny_ai_btn.click(
            lambda role: handle_authorize_ai_task(False, role),
            inputs=[role_selector],
            outputs=[chat_box, ai_status_box, audit_box],
        )

        # Wire Session Events
        close_sess_btn.click(
            handle_close_session,
            inputs=[role_selector],
            outputs=[chat_box, remote_status_box, ai_status_box, audit_box, session_feedback],
        )
        reset_sess_btn.click(
            handle_reset_session,
            outputs=[chat_box, remote_status_box, ai_status_box, audit_box, session_feedback],
        )
        clear_disk_btn.click(
            handle_clear_all_history_and_logs,
            outputs=[chat_box, remote_status_box, ai_status_box, audit_box, session_feedback],
        )

        # Wire Quick Message Template Buttons
        t_user1.click(
            lambda: ("👤 User (Client Computer)", "Hello, my computer has been running very slowly and the fan is constantly spinning loudly."),
            outputs=[role_selector, chat_input],
        )
        t_user2.click(
            lambda: ("👤 User (Client Computer)", "My RustDesk ID is 409 409 819. Ready for connection."),
            outputs=[role_selector, chat_input],
        )
        t_tech1.click(
            lambda: ("🛠️ Technician (Support Specialist)", "Hello! I am ready to assist you and diagnose the issue."),
            outputs=[role_selector, chat_input],
        )
        t_tech2.click(
            lambda: ("🛠️ Technician (Support Specialist)", "I have requested remote desktop control. Please click Accept on your screen to proceed."),
            outputs=[role_selector, chat_input],
        )

        # Wire Quick Demo Stepper Buttons
        demo_outputs = [role_selector, chat_input, chat_box, remote_status_box, ai_status_box, audit_box, session_feedback]
        s1.click(lambda: handle_quick_demo_step(1), outputs=demo_outputs)
        s2.click(lambda: handle_quick_demo_step(2), outputs=demo_outputs)
        s3.click(lambda: handle_quick_demo_step(3), outputs=demo_outputs)
        s4.click(lambda: handle_quick_demo_step(4), outputs=demo_outputs)
        s5.click(lambda: handle_quick_demo_step(5), outputs=demo_outputs)
        s6.click(lambda: handle_quick_demo_step(6), outputs=demo_outputs)
        s7.click(lambda: handle_quick_demo_step(7), outputs=demo_outputs)

        # Wire Periodic Live Auto-Sync for Multi-Device / Multi-Tab Synchronization
        sync_timer.tick(
            sync_session_display,
            inputs=[client_sync_state],
            outputs=[chat_box, remote_status_box, ai_status_box, audit_box, client_sync_state],
            show_progress="hidden",
        )

    return demo


if __name__ == "__main__":
    app = create_app()
    port = int(os.getenv("PORT", "7860"))
    host = os.getenv("HOST", "0.0.0.0")
    share = os.getenv("SHARE", "False").lower() in ("true", "1", "yes")
    print(f"Starting Remote Assistance Platform (Phase 1)...")
    print(f"- Local Access (PC): http://127.0.0.1:{port}")
    print(f"- Network Access (Mobile on Wi-Fi): http://192.168.1.17:{port}")
    app.launch(server_name=host, server_port=port, share=share)
