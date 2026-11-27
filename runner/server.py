"""Execute exactly one bundled check at a time, in an isolated runner service."""

import base64
import hmac
import json
import os
import signal
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore, Thread
from time import monotonic

from demo import demo_server

ROOT = Path(__file__).resolve().parent
CATALOG_PATH = ROOT.parent / "backend/apps/executions/catalog.json"
CATALOG = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
MODULES = Path(os.environ.get("QA_NODE_MODULES", ROOT.parent / "frontend/node_modules"))
LOG_LIMIT = 16_000
PNG_LIMIT = 768_000
SLOT = BoundedSemaphore(1)
ENV_KEYS = {
    "PATH",
    "PATHEXT",
    "PYTHONPATH",
    "SYSTEMROOT",
    "WINDIR",
    "TEMP",
    "TMP",
    "TMPDIR",
    "HOME",
    "USERPROFILE",
    "LOCALAPPDATA",
    "APPDATA",
    "PLAYWRIGHT_BROWSERS_PATH",
    "LD_LIBRARY_PATH",
}


def _stop_check(process):
    if process.poll() is not None:
        return
    if os.name == "posix":
        os.killpg(process.pid, signal.SIGKILL)
    else:
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        if process.poll() is None:
            process.kill()


def run_check(check_id):
    check = CATALOG[check_id]
    start = monotonic()
    with tempfile.TemporaryDirectory(prefix="agentqa-check-") as directory, demo_server() as demo:
        thread = Thread(target=demo.serve_forever, daemon=True)
        thread.start()
        try:
            return _execute(check, Path(directory), f"http://127.0.0.1:{demo.server_port}", start)
        finally:
            demo.shutdown()
            thread.join()


def _execute(check, directory, origin, start):
    env = {key: value for key, value in os.environ.items() if key.upper() in ENV_KEYS}
    env.update(QA_DEMO_ORIGIN=origin, QA_RUN_DIR=str(directory), QA_NODE_MODULES=str(MODULES))
    if check["framework"] == "pytest":
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-q",
            "--tb=short",
            f"{ROOT / 'checks_api.py'}::{check['selector']}",
        ]
    else:
        command = [
            "node",
            str(MODULES / "@playwright/test/cli.js"),
            "test",
            "--config",
            str(ROOT / "browser.config.cjs"),
            "--grep",
            f"{check['selector']}$",
        ]

    exit_code = None
    note = ""
    console = directory / "console.log"
    with console.open("wb") as output:
        try:
            with subprocess.Popen(
                command,
                cwd=directory,
                env=env,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=os.name == "posix",
            ) as process:
                try:
                    exit_code = process.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    _stop_check(process)
                    note = "The check exceeded its time limit.\n"
        except OSError:
            note = "The test framework could not be started.\n"

    with console.open("rb") as output:
        output.seek(max(0, console.stat().st_size - LOG_LIMIT))
        logs = note + output.read(LOG_LIMIT).decode("utf-8", errors="replace")
    status = _status(check["framework"], exit_code, directory)
    screenshot = directory / "checkout.png"
    image = ""
    if screenshot.exists() and screenshot.stat().st_size <= PNG_LIMIT:
        image = base64.b64encode(screenshot.read_bytes()).decode("ascii")
    return {"status": status, "duration_ms": round((monotonic() - start) * 1000), "logs": logs, "screenshot": image}


def _status(framework, exit_code, directory):
    if framework == "pytest":
        return {0: "passed", 1: "failed"}.get(exit_code, "error")
    report = directory / "report.json"
    if not report.exists() or exit_code not in (0, 1):
        return "error"
    data = json.loads(report.read_text(encoding="utf-8"))
    stats = data.get("stats", {})
    if data.get("errors"):
        return "error"
    if stats.get("unexpected"):
        return "failed"
    if stats.get("expected"):
        return "passed"
    return "skipped" if stats.get("skipped") else "error"


class RunnerHandler(BaseHTTPRequestHandler):
    def reply(self, status, result):
        payload = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self.reply(200 if self.path == "/health" else 404, {"status": "ready"})

    def do_POST(self):
        if self.path != "/run":
            self.reply(404, {"error": "Not found"})
            return
        token = os.environ.get("EXECUTION_RUNNER_TOKEN", "")
        if token and not hmac.compare_digest(
            self.headers.get("Authorization", "").encode(), f"Bearer {token}".encode()
        ):
            self.reply(403, {"error": "Forbidden"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length)) if 0 < length <= 1024 else None
            check = body["check"]
            if set(body) != {"check"} or not isinstance(check, str) or check not in CATALOG:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            self.reply(400, {"error": "Select a bundled check"})
            return
        if not SLOT.acquire(blocking=False):
            self.reply(503, {"error": "Runner busy"})
            return
        try:
            self.reply(200, run_check(check))
        except (OSError, ValueError):
            self.reply(500, {"error": "Runner could not complete the check"})
        finally:
            SLOT.release()


if __name__ == "__main__":
    host = os.environ.get("QA_RUNNER_BIND", "127.0.0.1")
    ThreadingHTTPServer((host, int(os.environ.get("QA_RUNNER_PORT", "8090"))), RunnerHandler).serve_forever()
