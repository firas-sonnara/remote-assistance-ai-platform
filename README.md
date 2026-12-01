# 🛡️ Remote Technical Assistance Platform — Phase 1 Demonstration Prototype

> **Approved Specification Reference:**  
> *"Plateforme de contrôle à distance (type TeamViewer) intégrant des modules de collaboration (type Microsoft Teams) et assistance technique IA"*  
> **Target Scope:** Phase 1 Demonstration Prototype (1–2 weeks delivery scope).

---

## 📌 Table of Contents
1. [Overview & Project Objective](#-overview--project-objective)
2. [What Is Implemented vs. What Remains Incomplete](#-what-is-implemented-vs-what-remains-incomplete)
3. [Architecture & Phase 1 Assistance Workflow](#-architecture--phase-1-assistance-workflow)
4. [Project Structure](#-project-structure)
5. [Prerequisites (Windows 10/11)](#-prerequisites-windows-1011)
6. [Installation & Setup](#-installation--setup)
7. [Configuring & Starting Local Open-Source AI (Ollama)](#-configuring--starting-local-open-source-ai-ollama)
8. [Running the Application](#-running-the-application)
9. [Step-by-Step Demonstration Guide](#-step-by-step-demonstration-guide)
10. [Remote Desktop Control (RustDesk Workflow)](#-remote-desktop-control-rustdesk-workflow)
11. [Running the Automated Test Suite](#-running-the-automated-test-suite)
12. [Known Limitations & Security Considerations](#-known-limitations--security-considerations)
13. [Roadmap to Future Phases](#-roadmap-to-future-phases)

---

## 💡 Overview & Project Objective

This prototype is a working demonstration of an integrated technical assistance platform for Windows desktop environments. It brings together three complementary capabilities into a single assistance workflow:

1. **Collaboration Chat:** Real-time text exchange between a **User** (requesting assistance) and a **Technician** (diagnosing and remediating issues).
2. **Remote Computer Control (RustDesk Workflow):** A secure remote-control bridge with explicit user authorization, visible active session indicators, and one-click user termination.
3. **Predefined Authorized AI Assistant:** A local open-source AI agent (powered by **Ollama** with a deterministic local engine fallback) capable of executing an authorized system health diagnostic and saving structured reports.
4. **Session Traceability:** A tamper-evident chronological event log that records session initialization, chat messages, remote access requests, user authorization decisions, tool executions, and session closure.

---

## ⚖️ What Is Implemented vs. What Remains Incomplete

### ✅ Fully Implemented in Phase 1
- **User <-> Technician Collaboration Chat:** Two-role conversation with distinct badges, timestamps, and chronological tracking.
- **Remote Control Consent Lifecycle:**
  - Technician requests remote control.
  - User explicitly **Accepts** or **Refuses**.
  - Visible active session banner with Host ID and one-time PIN.
  - User can **Terminate** the session at any moment.
- **Predefined Authorized AI Diagnostic Task:**
  - Diagnoses Windows OS, CPU load, RAM usage, disk capacity, and network reachability.
  - Explains the task and privacy guarantees prior to execution.
  - Requires **explicit user authorization** before collecting system metrics.
  - Saves markdown reports in the sandboxed [`reports/`](reports/) directory.
- **Local & Open-Source AI Engine:**
  - Configured to query **Ollama** locally at `http://localhost:11434` (e.g., `llama3.2`, `mistral`, `qwen2.5:1.5b`).
  - **Zero cloud API keys required**; no sensitive diagnostic data leaves the machine.
  - Includes a built-in deterministic local analysis fallback if Ollama is not installed or offline.
- **Complete End-to-End Demonstration Stepper:** Interactive 7-step sequence allowing rapid demonstration of the complete workflow to clients or evaluators.
- **Comprehensive Audit Trail:** All events are logged and exportable to JSON.

### ⏳ Intentionally Deferred to Phase 2 & Phase 3 (As per Cahier des Charges)
- **Audio/Video Calls & Screen Sharing Streams:** (Phase 2 — WebRTC / LiveKit integration).
- **Persistent Multi-Tenant Databases:** (Phase 2/3 — PostgreSQL, user accounts, and role-based permissions).
- **Embedded Web-Based Remote Viewer Canvas:** (Phase 2 — Web-based VNC/RDP canvas or deep RustDesk WebAssembly client).
- **Centralized Administration Portal:** (Phase 3 — Fleet management, ticket assignment, and centralized audit databases).

---

## 🏛️ Architecture & Phase 1 Assistance Workflow

```
┌────────────────────────────────────────────────────────────────────────┐
│             Web/Desktop Interface (Gradio - Localhost:7860)            │
├──────────────────────────────┬─────────────────────────────────────────┤
│    COLLABORATION CHAT        │        WORKFLOW CONTROLS & STATUS       │
│                              │                                         │
│  👤 User: "My PC is slow"    │  [📡 Request Remote Control]            │
│  🛠️ Tech: "I'll inspect it"  │  [✅ User Accepts] / [❌ Refuses]       │
│  ℹ️ System: [Event Notice]   │  🔴 Status: ACTIVE (Host ID: 984 213)   │
│                              │  [🛑 Terminate Remote Session]          │
│                              │                                         │
│                              │  [📋 Request AI System Diagnostic]      │
│                              │  [🔓 User: Authorize] / [🚫 Deny]       │
│                              │  🩺 Live Health Verdict & Report Saved  │
├──────────────────────────────┴─────────────────────────────────────────┤
│        SESSION AUDIT TRAIL (Chronological Traceability Log)            │
│  [12:00:00] SESSION_STARTED -> [12:00:15] CHAT -> [12:00:30] CONSENT...│
└────────────────────────────────────────────────────────────────────────┘
                                    │
           ┌────────────────────────┴────────────────────────┐
           ▼                                                 ▼
┌─────────────────────────┐                       ┌──────────────────────┐
│  tools.py (Safe Tools)  │                       │  Local AI (agent.py) │
│ - get_system_info       │                       │ - Ollama (llama3.2)  │
│ - get_diagnostic_report │                       │ - Local Fallback     │
│ - save_diagnostic_report│                       │   Rule Engine        │
└─────────────────────────┘                       └──────────────────────┘
```

---

## 📁 Project Structure

```
prototype-1/
├── app.py              # Main Gradio application: Chat, Remote Control & AI integration
├── session.py          # Session state machine, chat store, consent lifecycle & audit log
├── agent.py            # Local AI diagnostic agent (Ollama client + local fallback engine)
├── tools.py            # Predefined, safe, sandboxed system diagnostic tools
├── config.py           # Configuration loader, Ollama detection & paths
├── test_prototype.py   # Comprehensive automated test suite (12 tests)
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
├── .gitignore          # Version control ignore rules
├── README.md           # Documentation and guides
└── reports/            # Sandboxed directory for generated reports & audit exports
    └── .gitkeep
```

---

## ⚙️ Prerequisites (Windows 10/11)

- **Operating System:** Windows 10 or 11 (64-bit)
- **Python:** Python 3.10, 3.11, or 3.12 (Python 3.11 tested and verified)
- **Web Browser:** Google Chrome, Microsoft Edge, or Mozilla Firefox
- **Optional:** [RustDesk](https://rustdesk.com/download) for testing live peer-to-peer remote desktop sessions.
- **Optional:** [Ollama](https://ollama.com) for running open-source LLMs locally.

---

## 🚀 Installation & Setup

Open **Windows PowerShell** in this project folder:

```powershell
# 1. Verify Python launcher
py -3.11 --version

# 2. Create Python virtual environment (if not already created)
py -3.11 -m venv .venv

# 3. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 4. Install dependencies
pip install -r requirements.txt

# 5. Create local configuration file
Copy-Item .env.example .env
```

> **PowerShell ExecutionPolicy Note:**  
> If PowerShell displays a script execution error when running `Activate.ps1`, run:  
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`  
> and run `.\.venv\Scripts\Activate.ps1` again.

---

## 🦙 Configuring & Starting Local Open-Source AI (Ollama)

This prototype does **NOT** require any paid cloud API key. It uses local open-source AI:

1. Download and install Ollama from [ollama.com](https://ollama.com).
2. Start Ollama and download a recommended lightweight open model:
   ```powershell
   ollama run llama3.2
   ```
   *(Alternative lightweight models: `ollama run qwen2.5:1.5b` or `ollama run mistral`)*
3. Verify Ollama is running at `http://localhost:11434`.

> **Built-in Fallback:**  
> If Ollama is not installed or offline, the prototype automatically switches to its **built-in deterministic local diagnostic engine**. The entire workflow, tool execution, report generation, and audit logging work 100% reliably out of the box!

---

## 🖥️ Running the Application

In your activated virtual environment:

```powershell
python app.py
```

Open your browser at: **`http://127.0.0.1:7860`**

---

## 🎬 Step-by-Step Demonstration Guide

You can simulate both the User and Technician perspectives from a single interface or by opening two browser windows.

### End-to-End Scenario:
1. **Report Issue (User):**
   - Select **👤 User** in the role selector.
   - Type: `"My computer has been running very slowly and freezing."` Click **Send Message**.
2. **Technician Responds:**
   - Select **🛠️ Technician**.
   - Type: `"Hello! I will help you diagnose the issue. Requesting remote access now."` Click **Send Message**.
3. **Request Remote Control (Technician):**
   - Click **📡 Technician: Request Remote Control**.
   - Notice the status changes to `AWAITING AUTHORIZATION`.
4. **Explicit Consent (User):**
   - Switch back to **👤 User**.
   - Click **✅ User: Accept Remote Control**.
   - Status changes to `ACTIVE REMOTE SESSION` displaying the Host ID and one-time PIN.
5. **Propose AI Diagnostic (Technician):**
   - Switch to **🛠️ Technician**.
   - Click **📋 Request AI System Diagnostic**.
   - The AI assistant explains what hardware metrics will be inspected and guarantees privacy.
6. **User Authorization & Diagnostic Execution:**
   - Switch to **👤 User**.
   - Click **🔓 User: Authorize Diagnostic**.
   - Tools run locally, collect CPU/RAM/Disk/Network metrics, generate recommendations, and save a report into `reports/`.
7. **Session Termination & Close:**
   - Click **🛑 Terminate Remote Control**.
   - Click **🔒 Close Assistance Session & Export Audit Trail**.
   - Notice the complete chronological audit trail exported to `reports/audit_SESS-XXXX.json`.

*(Tip: You can also click the quick buttons in the **🎬 Quick Demonstration Scenario Stepper** accordion to run each step instantly!)*

---

## 🖥️ Remote Desktop Control (RustDesk Workflow)

[RustDesk](https://rustdesk.com) is the open-source remote-desktop solution selected for Phase 1.

### Operational Workflow:
1. **Explicit Consent First:** The application guarantees that remote access credentials (Host ID & one-time PIN) are only activated after the computer user explicitly clicks **Accept**.
2. **Launch RustDesk:**
   - Click **🚀 Open RustDesk App**.
   - If installed locally, RustDesk opens automatically.
   - If not installed, the application opens the official download page: `https://rustdesk.com/download`.
3. **Connecting Two Computers:**
   - **Host Computer (Client):** Opens RustDesk, displays ID.
   - **Technician Computer:** Enters Host ID and clicks **Connect**.
   - **Host User:** Clicks **Accept** on their physical screen.
4. **Instant Termination:** The local user retains absolute authority and can terminate the session at any moment via the **🛑 Terminate** button.

---

## 🧪 Running the Automated Test Suite

A complete verification suite covering all 12 Phase 1 requirements is included:

```powershell
.\.venv\Scripts\python.exe test_prototype.py
```

### Verified Test Cases:
- `test_01_application_startup_and_imports`: Confirms dependencies and UI graph initialization.
- `test_02_user_technician_chat_exchange`: Tests real message exchange between User and Technician.
- `test_03_remote_control_request`: Validates remote control request state transition.
- `test_04_remote_control_consent_and_termination`: Tests explicit consent, refusal, and termination.
- `test_05_no_false_remote_session_claim`: Verifies the app never claims an active session without consent.
- `test_06_ai_diagnostic_tool_real_metrics`: Collects real CPU, RAM, and disk metrics.
- `test_07_unauthorized_ai_execution_blocked`: Proves that unauthorized diagnostic execution is rejected.
- `test_08_authorized_ai_execution_and_report_saving`: Verifies authorized execution and report creation in `reports/`.
- `test_09_path_traversal_sanitization`: Verifies security against directory traversal attacks.
- `test_10_missing_ollama_graceful_handling`: Verifies graceful degradation to the local rule engine when Ollama is offline.
- `test_11_session_audit_trail_and_export`: Verifies tamper-evident chronological event logging and JSON export.
- `test_12_complete_demonstration_workflow`: Validates the complete 7-step assistance scenario end-to-end.

---

## 🔒 Known Limitations & Security Considerations

1. **In-Memory Demonstration State:**  
   Session state is stored in Python memory for the Phase 1 demonstration. In Phase 2, a persistent database (PostgreSQL) will be introduced.
2. **Local AI Model Constraints:**  
   Local inference requires hardware capable of running Ollama (4–8 GB RAM for 1.5B–3B models). The built-in rule engine handles machines without GPU/Ollama.
3. **RustDesk Process Decoupling:**  
   RustDesk operates as an external application rather than an in-browser streaming canvas. This guarantees security, performance, and compliance with the Phase 1 scope.
4. **Security Allowlist:**  
   The AI agent operates under strict constraints: arbitrary command execution, arbitrary code generation, and unrestricted filesystem access are strictly forbidden.

---

## 🗺️ Roadmap to Future Phases

- **Phase 2 (Collaboration & Infrastructure):**
  - Integrated audio/video calling using WebRTC / LiveKit.
  - User authentication and role-based permissions (JWT / OAuth2).
  - Web-based remote desktop viewer canvas.
- **Phase 3 (Enterprise & Administration):**
  - Centralized technician management portal.
  - Multi-tenant PostgreSQL database for tickets, sessions, and logs.
  - Inactivity detection and automated session timeouts.
