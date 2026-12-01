"""
Configuration module for Remote Technical Assistance Platform (Phase 1).
Configures local paths, Ollama local AI server settings, and RustDesk parameters.
No paid external cloud APIs or subscriptions are required.
"""

import os
from pathlib import Path
from typing import Tuple, List
import urllib.request
import json
from dotenv import load_dotenv

# Base project directory
BASE_DIR = Path(__file__).resolve().parent

# Load .env if present in project root
load_dotenv(dotenv_path=BASE_DIR / ".env")

# Sandboxed Reports Directory
REPORTS_DIR = BASE_DIR / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Local AI Configuration (Ollama - Open Source & Local)
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2").strip()
SUPPORTED_LOCAL_MODELS = ["llama3.2", "mistral", "qwen2.5:1.5b", "qwen2.5:0.5b", "tinyllama"]

# RustDesk Remote Desktop Configuration
RUSTDESK_DOWNLOAD_URL = "https://rustdesk.com/download"
RUSTDESK_DOCS_URL = "https://rustdesk.com/docs/en/manual/quick-start/"

# Common RustDesk executable paths on Windows
LOCAL_APPDATA = os.getenv("LOCALAPPDATA", "")
PROGRAM_FILES = os.getenv("ProgramFiles", "C:\\Program Files")
PROGRAM_FILES_X86 = os.getenv("ProgramFiles(x86)", "C:\\Program Files (x86)")

POSSIBLE_RUSTDESK_PATHS = [
    Path(PROGRAM_FILES) / "RustDesk" / "rustdesk.exe",
    Path(PROGRAM_FILES_X86) / "RustDesk" / "rustdesk.exe",
    Path(LOCAL_APPDATA) / "RustDesk" / "rustdesk.exe",
]


def check_ollama_status() -> Tuple[bool, str, List[str]]:
    """
    Checks if the local Ollama server is running and lists installed models.
    Does not require any external internet connection.

    Returns:
        Tuple[bool, str, List[str]]:
            - is_running: True if Ollama is reachable at localhost:11434
            - status_message: Descriptive status
            - available_models: List of model names installed locally in Ollama
    """
    tags_url = f"{OLLAMA_BASE_URL}/api/tags"
    try:
        req = urllib.request.Request(tags_url, headers={"User-Agent": "AssistancePlatform/1.0"})
        with urllib.request.urlopen(req, timeout=1.5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
                if models:
                    return True, f"Ollama is running locally with {len(models)} model(s).", models
                else:
                    return True, "Ollama is running, but no models are installed yet.", []
    except Exception:
        pass

    return (
        False,
        "Ollama is not running at http://localhost:11434. Local rule-based engine will be used.",
        [],
    )
