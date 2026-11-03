"""Start the real Streamlit server, check HTTP, and always stop the test process."""

import json
import os
import socket
import subprocess
import sys
import time

import requests

from src.config import REPORTS, ROOT
from src.llm_service import available_ollama_models


def main():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    command = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.headless=true",
        "--server.address=127.0.0.1",
        f"--server.port={port}",
    ]
    REPORTS.mkdir(exist_ok=True)
    payload = {
        "command": "python -m streamlit run app.py --server.headless=true "
        "--server.address=127.0.0.1 --server.port=<temporary port>",
        "url": url,
        "python": sys.version.split()[0],
        "health_ok": False,
        "root_http_ok": False,
        "process_stopped": False,
        "ollama_models_detected": available_ollama_models(),
        "browser_visual_check": "This script checks HTTP only. See browser_verification.json for separate real browser checks.",
        "ui_verification": "Streamlit AppTest covers example selection, submit, source "
        "display, index rebuild, counters, clear, and empty input.",
    }
    with (REPORTS / "local-streamlit.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=os.environ.copy(),
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        try:
            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(
                        "Streamlit exited before becoming healthy. Check local-streamlit.log"
                    )
                try:
                    response = requests.get(url + "/_stcore/health", timeout=1)
                    if response.status_code == 200 and response.text.strip() == "ok":
                        payload["health_ok"] = True
                        break
                except requests.RequestException:
                    pass
                time.sleep(0.25)
            root = requests.get(url, timeout=5)
            payload["root_http_ok"] = root.status_code == 200 and "streamlit" in root.text.lower()
            assert payload["health_ok"] and payload["root_http_ok"], "HTTP verification failed"
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            payload["process_stopped"] = process.poll() is not None
            (REPORTS / "local_verification.json").write_text(json.dumps(payload, indent=2), "utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
