"""
Local AI Diagnostic Agent for Remote Technical Assistance Platform (Phase 1).
Integrates with Ollama (local open-source LLMs like Llama 3.2, Mistral, or Qwen)
with a built-in deterministic local analysis fallback when Ollama is offline.
Strictly local: no external cloud APIs or subscriptions required.
"""

import json
import urllib.request
import urllib.error
from typing import Dict, Any, Tuple, List, Optional

import config


class LocalDiagnosticAgent:
    """
    Manages the authorized technical diagnostic task using a local open-source model.
    Adheres strictly to the allowlist of predefined tools and requires explicit user consent.
    """

    ALLOWED_TOOLS = [
        "get_diagnostic_report",
        "get_system_info",
        "save_diagnostic_report",
    ]

    def __init__(
        self,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
    ):
        self.base_url = base_url or config.OLLAMA_BASE_URL
        self.model_name = model_name or config.OLLAMA_MODEL

    def get_status(self) -> Tuple[bool, str, List[str]]:
        """Checks if local Ollama server is reachable and lists models."""
        return config.check_ollama_status()

    def get_task_explanation(self) -> str:
        """
        Explains what the authorized task will do before requesting user consent.
        """
        return (
            "**Task Description:** System Health & Hardware Diagnostics\n\n"
            "**What will be inspected:**\n"
            "- Operating system version and architecture\n"
            "- CPU core count and current load percentage\n"
            "- Total, available, and percentage RAM utilization\n"
            "- System drive storage capacity and free disk space\n"
            "- Non-sensitive DNS socket connectivity test (to verify internet access)\n\n"
            "**Privacy & Security Guarantees:**\n"
            "- No personal files, user directories, or passwords will be read.\n"
            "- No system settings will be altered.\n"
            "- No data will be sent to external cloud APIs.\n"
            "- All diagnostics are processed locally on this computer.\n\n"
            "*Explicit user authorization is required before execution.*"
        )

    def analyze_diagnostics(self, metrics: Dict[str, Any]) -> str:
        """
        Generates a structured technical assessment of the collected diagnostic metrics.
        Attempts to query the local Ollama LLM; falls back to deterministic local rule engine if offline.
        """
        is_running, _, models = self.get_status()

        # If Ollama is running and has models, try local model inference
        if is_running and models:
            selected_model = self.model_name if self.model_name in models else models[0]
            try:
                llm_output = self._query_ollama(selected_model, metrics)
                if llm_output and llm_output.strip():
                    return (
                        f"{llm_output.strip()}\n\n"
                        f"*(Analyzed locally by Ollama model: `{selected_model}`)*"
                    )
            except Exception as e:
                # Log and proceed to robust local rule-based fallback
                print(f"[Ollama Query Notice] {e}; using local rule-based engine.")

        # Local deterministic analysis engine (guaranteed to always work with 0 external dependencies)
        return self._generate_rule_based_analysis(metrics)

    def _query_ollama(self, model: str, metrics: Dict[str, Any]) -> str:
        """Queries local Ollama endpoint via REST API."""
        prompt = (
            "You are a technical support diagnostic assistant. Analyze these system metrics "
            "and provide a concise technical summary and actionable recommendations for the technician:\n\n"
            f"{json.dumps(metrics, indent=2)}\n\n"
            "Format your answer with:\n"
            "1. Overall Health Status\n"
            "2. Metric Breakdown (CPU, RAM, Disk, Network)\n"
            "3. Actionable Recommendations"
        )

        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.2,
            },
        }

        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=10.0) as resp:
            if resp.status == 200:
                result = json.loads(resp.read().decode("utf-8"))
                return result.get("response", "")
        return ""

    @staticmethod
    def _generate_rule_based_analysis(metrics: Dict[str, Any]) -> str:
        """
        Deterministic, local rule-based diagnostic assessment.
        Ensures the Phase 1 demonstration succeeds completely without requiring Ollama installation.
        """
        status = metrics.get("status", "Healthy")
        cpu = metrics.get("cpu_usage_percent", 0)
        cores = metrics.get("cpu_cores", "Unknown")
        ram_pct = metrics.get("ram_usage_percent", 0)
        ram_avail = metrics.get("ram_available_gb", 0)
        ram_total = metrics.get("ram_total_gb", 0)
        disk_pct = metrics.get("disk_usage_percent", 0)
        disk_free = metrics.get("disk_free_gb", 0)
        disk_total = metrics.get("disk_total_gb", 0)
        disk_drive = metrics.get("disk_drive", "C:\\")
        net_ok = metrics.get("network_connected", False)

        findings = []
        recommendations = []

        # CPU assessment
        if cpu > 85:
            findings.append(f"⚠️ High processor load: {cpu}% across {cores} cores.")
            recommendations.append("Investigate high CPU consumption processes in Task Manager.")
        else:
            findings.append(f"✅ CPU load is normal at {cpu}% ({cores} logical cores).")

        # RAM assessment
        if ram_pct > 90:
            findings.append(f"⚠️ Critical memory consumption: {ram_pct}% used ({ram_avail} GB free of {ram_total} GB).")
            recommendations.append("Free up memory by terminating inactive high-memory processes.")
        elif ram_pct > 75:
            findings.append(f"ℹ️ Moderate memory usage: {ram_pct}% used ({ram_avail} GB free).")
        else:
            findings.append(f"✅ Memory usage is optimal: {ram_pct}% ({ram_avail} GB available).")

        # Storage assessment
        if disk_pct > 90:
            findings.append(f"⚠️ Low disk capacity on {disk_drive}: {disk_pct}% full ({disk_free} GB free of {disk_total} GB).")
            recommendations.append("Perform Windows Disk Cleanup and clear temporary files.")
        else:
            findings.append(f"✅ Storage capacity on {disk_drive} is healthy: {disk_pct}% utilized ({disk_free} GB free).")

        # Network assessment
        if net_ok:
            findings.append("✅ Local DNS resolution and internet reachability verified.")
        else:
            findings.append("⚠️ Network socket probe failed. Internet connectivity is unavailable or firewalled.")
            recommendations.append("Inspect network adapter configuration and router gateway.")

        if not recommendations:
            recommendations.append("No immediate remediation required. System is operating normally.")

        findings_text = "\n".join([f"- {f}" for f in findings])
        recs_text = "\n".join([f"- {r}" for r in recommendations])

        return (
            f"### 🩺 Technical Diagnostic Evaluation\n\n"
            f"**Overall Health Verdict:** `{status}`\n\n"
            f"#### Metric Observations:\n{findings_text}\n\n"
            f"#### Technician Recommendations:\n{recs_text}\n\n"
            f"*(Generated locally by Built-in Diagnostic Engine)*"
        )
