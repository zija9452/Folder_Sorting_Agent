"""Local web server: serves the UI (Next.js static build) and the API.

It only listens on 127.0.0.1, so it is reachable from this computer only.
"""

from __future__ import annotations

import ctypes
import json
import re
import os
import shutil
import string
import subprocess
import sys
import threading
import traceback
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Absolute imports, so this file also works when started directly (`uv run server.py`)
from sorter import mover
from sorter.config import UNKNOWN_CUSTOMER, load_rules
from sorter.plan import is_locked, read_plan, write_plan, write_status
from sorter.scanner import KIND_CUSTOMER, is_hidden_system, scan

APP_DIR = Path(os.environ.get("SORTER_APP_DIR", Path(__file__).resolve().parents[3]))
UI_DIR = Path(os.environ.get("SORTER_UI_DIR", APP_DIR / "frontend" / "out"))
SETTINGS = APP_DIR / "settings.json"
PORT = int(os.environ.get("SORTER_PORT", "47821"))

WORK_DIR_NAME = "_sorting"
PLAN_NAME = "sorting_plan.xlsx"
LOG_NAME = "move_log.csv"
INFO_NAME = "scan_info.json"
SKIP_BROWSE = {"system volume information", "$recycle.bin"}


def work_paths(output: str) -> tuple[Path, Path]:
    """The plan and the log live inside the output folder, in '_sorting'."""
    w = Path(output) / WORK_DIR_NAME
    return w / PLAN_NAME, w / LOG_NAME


# ------------------------------------------------------------------ background job
@dataclass
class Job:
    state: str = "idle"          # idle | scanning | sorting | undoing | cleaning | done | error
    action: str = ""
    done: int = 0
    total: int = 0
    current: str = ""
    message: str = ""
    result: dict = field(default_factory=dict)


JOB = Job()
LOCK = threading.Lock()


def _busy() -> bool:
    return JOB.state in ("scanning", "sorting", "undoing", "cleaning")


def _run(action: str, state: str, fn) -> None:
    """Run one long task in a background thread. Only one task at a time."""
    with LOCK:
        if _busy():
            raise HTTPException(409, "Another task is already running. Please wait.")
        JOB.state, JOB.action = state, action
        JOB.done = JOB.total = 0
        JOB.current = JOB.message = ""
        JOB.result = {}

    def target():
        try:
            JOB.result = fn() or {}
            JOB.state = "done"
        except Exception as ex:  # noqa: BLE001 - show any error to the user
            traceback.print_exc()
            JOB.state = "error"
            JOB.message = str(ex)

    threading.Thread(target=target, daemon=True).start()


# ------------------------------------------------------------------ helpers
def _volume_label(root: str) -> str:
    if os.name != "nt":
        return ""
    buf = ctypes.create_unicode_buffer(261)
    ok = ctypes.windll.kernel32.GetVolumeInformationW(root, buf, 261, None, None, None, None, 0)
    return buf.value if ok else ""


def _check_paths(source: str, output: str) -> tuple[str, str]:
    source = os.path.abspath(source)
    output = os.path.abspath(output)
    if not os.path.isdir(source):
        raise HTTPException(400, f"Folder not found: {source}")
    if os.path.normcase(source) == os.path.normcase(output):
        raise HTTPException(400, "The folder to scan and the Sorted folder cannot be the same.")
    if mover.is_inside(source, output):
        raise HTTPException(400, "The folder to scan cannot be inside the Sorted folder.")
    return source, output


def _summary(units, plan_file: Path, errors=None) -> dict:
    cust = [u for u in units if u.kind == KIND_CUSTOMER]
    years: dict[int, int] = {}
    for u in units:
        years[u.year] = years.get(u.year, 0) + 1
    customers: dict[str, int] = {}
    for u in cust:
        customers[u.group] = customers.get(u.group, 0) + 1
    ordered = sorted(units, key=lambda u: (u.group != UNKNOWN_CUSTOMER, u.kind, u.group.lower(), u.latest))
    return {
        "plan": str(plan_file),
        "items": len(units),
        "customer_projects": len(cust),
        "other_items": len(units) - len(cust),
        "unknown": sum(u.group == UNKNOWN_CUSTOMER for u in units),
        "files": sum(u.files for u in units),
        "size_gb": round(sum(u.size for u in units) / 1e9, 1),
        "years": sorted(years.items()),
        "customers": sorted(customers.items(), key=lambda kv: -kv[1]),
        "errors": (errors or [])[:30],
        "preview": [
            {"kind": u.kind, "group": u.group, "name": u.name, "date": u.latest.strftime("%Y-%m-%d"),
             "files": u.files, "source": u.source}
            for u in ordered[:500]
        ],
    }


# ------------------------------------------------------------------ api
app = FastAPI(title="Folder Sorter")
app.add_middleware(  # only needed while developing the UI with `npm run dev`
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ScanReq(BaseModel):
    source: str
    output: str


class OutputReq(BaseModel):
    output: str


class OpenReq(BaseModel):
    path: str


APP_ID = "folder-sorter"


SELF_URL = ""          # set by start_server()
_last_open = 0.0


def open_browser(min_gap: float = 15.0) -> None:
    """Open the app page, but not twice within a few seconds (avoids duplicate tabs
    when the .exe is double-clicked again while it is still starting)."""
    global _last_open
    import time

    now = time.monotonic()
    if SELF_URL and now - _last_open >= min_gap:
        _last_open = now
        webbrowser.open(SELF_URL)


@app.get("/api/ping")
def ping():
    """Lets a second copy of the app find the one that is already running."""
    return {"app": APP_ID}


@app.post("/api/show")
def show():
    """A second copy was started: show the page from this copy instead."""
    open_browser()
    return {"ok": True}


@app.get("/api/drives")
def drives():
    out = []
    for letter in string.ascii_uppercase:
        root = f"{letter}:\\"
        if not os.path.exists(root):
            continue
        try:
            du = shutil.disk_usage(root)
        except OSError:
            continue
        out.append({
            "root": root,
            "label": _volume_label(root),
            "total_gb": round(du.total / 1e9, 1),
            "free_gb": round(du.free / 1e9, 1),
            "used_gb": round(du.used / 1e9, 1),
        })
    return out


UNC_SERVER_RE = re.compile(r"^\\\\([^\\/]+)[\\/]?$")      # \\srv-1
UNC_SHARE_RE = re.compile(r"^(\\\\[^\\/]+)[\\/][^\\/]+[\\/]?$")  # \\srv-1\D


def _network_shares(server: str) -> list[str]:
    """Shared folders on a network computer, e.g. \\\\srv-1 -> ['D', 'E', 'F']."""
    try:
        out = subprocess.run(
            ["net", "view", f"\\\\{server}"],
            capture_output=True, text=True, timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    shares, started = [], False
    for line in out.splitlines():
        if line.startswith("---"):
            started = True
            continue
        if started and line.strip() and not line.lower().startswith("the command"):
            # columns: name, type, ... (a share name can contain spaces, the type is "Disk")
            m = re.match(r"^(.+?)\s{2,}Disk\b", line)
            if m:
                shares.append(m.group(1).strip())
    return shares


@app.get("/api/folders")
def folders(path: str):
    """List the sub-folders of a path (used by the folder picker).

    Also works for network paths: '\\\\srv-1' lists its shared folders.
    """
    path = path.strip().strip('"')
    m = UNC_SERVER_RE.match(path)
    if m:
        shares = _network_shares(m.group(1))
        if not shares:
            raise HTTPException(404, f"No shared folders found on {path}, or the computer cannot be reached.")
        server_path = f"\\\\{m.group(1)}"
        return {
            "path": server_path,
            "parent": None,
            "folders": [{"name": s, "path": f"{server_path}\\{s}"} for s in shares],
        }
    if not os.path.isdir(path):
        raise HTTPException(404, "Folder not found, or no access to it.")
    items = []
    try:
        for e in sorted(os.scandir(path), key=lambda e: e.name.lower()):
            if e.is_dir() and e.name.lower() not in SKIP_BROWSE and not is_hidden_system(e):
                items.append({"name": e.name, "path": os.path.join(path, e.name)})
    except OSError as ex:
        raise HTTPException(400, str(ex)) from ex
    share = UNC_SHARE_RE.match(path)
    if share:  # top of a network share: going up shows the computer's shares
        parent = share.group(1)
    else:
        parent = os.path.dirname(path.rstrip("\\/"))
        parent = parent if parent and parent != path else None
    return {"path": path, "parent": parent, "folders": items}


@app.get("/api/status")
def status():
    return {
        "state": JOB.state, "action": JOB.action, "done": JOB.done, "total": JOB.total,
        "current": JOB.current, "message": JOB.message, "result": JOB.result,
    }


@app.post("/api/scan")
def start_scan(req: ScanReq):
    source, output = _check_paths(req.source, req.output)
    plan_file, _ = work_paths(output)
    if is_locked(plan_file):
        raise HTTPException(409, "The Excel plan is open. Please close it first.")

    def job():
        rules = load_rules(SETTINGS)

        def prog(n, cur):
            JOB.done, JOB.current = n, cur

        s = scan(source, rules, exclude=[Path(output)], progress=prog)
        write_plan(plan_file, s.units, output, source)
        (plan_file.parent / INFO_NAME).write_text(json.dumps({"source": source, "output": output}), encoding="utf-8")
        return _summary(s.units, plan_file, errors=s.errors)

    _run("scan", "scanning", job)
    return {"ok": True}


@app.get("/api/plan")
def plan_info(output: str):
    plan_file, log_file = work_paths(os.path.abspath(output))
    info = {"exists": plan_file.exists(), "plan": str(plan_file), "can_undo": log_file.exists(),
            "locked": is_locked(plan_file), "source": _scanned_source(output)}
    if plan_file.exists() and not info["locked"]:
        rows = read_plan(plan_file)
        info.update({
            "rows": len(rows),
            "to_move": sum(r.move and not r.status.lower().startswith("moved") for r in rows),
            "moved": sum(r.status.lower().startswith("moved") for r in rows),
            "unknown": sum(r.group == UNKNOWN_CUSTOMER and r.move for r in rows),
        })
    return info


@app.post("/api/sort")
def start_sort(req: OutputReq):
    output = os.path.abspath(req.output)
    plan_file, log_file = work_paths(output)
    if not plan_file.exists():
        raise HTTPException(400, "Please run a scan first.")
    if is_locked(plan_file):
        raise HTTPException(409, "The Excel plan is open. Save and close it, then press Sort.")

    def job():
        def prog(d, t, c):
            JOB.done, JOB.total, JOB.current = d, t, c
        return mover.sort_from_plan(plan_file, output, log_file, prog)

    _run("sort", "sorting", job)
    return {"ok": True}


@app.post("/api/undo")
def start_undo(req: OutputReq):
    output = os.path.abspath(req.output)
    plan_file, log_file = work_paths(output)
    if not log_file.exists():
        raise HTTPException(400, "There is nothing to undo.")

    def job():
        def prog(d, t, c):
            JOB.done, JOB.total, JOB.current = d, t, c
        res = mover.undo(log_file, output, prog)
        # Clear the Status column so the same plan can be sorted again
        if plan_file.exists() and not is_locked(plan_file):
            rows = read_plan(plan_file)
            write_status(plan_file, {r.row: ("", "") for r in rows if r.status})
        return res

    _run("undo", "undoing", job)
    return {"ok": True}


def _scanned_source(output: str) -> str | None:
    f = Path(output) / WORK_DIR_NAME / INFO_NAME
    try:
        return json.loads(f.read_text(encoding="utf-8"))["source"]
    except (OSError, ValueError, KeyError):
        return None


@app.post("/api/cleanup")
def start_cleanup(req: OutputReq):
    """'Done' button: remove old folders that are now empty."""
    output = os.path.abspath(req.output)
    _, log_file = work_paths(output)
    source = _scanned_source(output)
    if not log_file.exists() or not source:
        raise HTTPException(400, "Nothing to clean up. Please sort first.")

    def job():
        return mover.cleanup_empty_folders(log_file, source)

    _run("cleanup", "cleaning", job)
    return {"ok": True}


@app.post("/api/open")
def open_path(req: OpenReq):
    """Open the Excel plan or a folder in Windows."""
    if not os.path.exists(req.path):
        raise HTTPException(404, "Not found")
    if os.name == "nt":
        os.startfile(req.path)  # noqa: S606
    return {"ok": True}


# ------------------------------------------------------------------ UI
if UI_DIR.exists():
    app.mount("/_next", StaticFiles(directory=UI_DIR / "_next"), name="next")

    @app.get("/{full_path:path}")
    def ui(full_path: str):
        f = (UI_DIR / full_path).resolve()
        if full_path and f.is_file() and UI_DIR.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(UI_DIR / "index.html")


def _free_port(start: int) -> int:
    """Use the first free port from `start`, in case another program already uses it."""
    import socket

    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit("No free port found. Please restart the computer and try again.")


def find_running() -> str | None:
    """Return the URL of a Folder Sorter that is already running, if any."""
    import urllib.request

    for port in range(PORT, PORT + 10):
        url = f"http://127.0.0.1:{port}"
        try:
            with urllib.request.urlopen(url + "/api/ping", timeout=0.5) as r:
                if json.load(r).get("app") == APP_ID:
                    return url
        except (OSError, ValueError):
            continue
    return None


def start_server() -> tuple[uvicorn.Server, str]:
    """Start the server in a background thread. Returns (server, url)."""
    port = _free_port(PORT)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None)
    server = uvicorn.Server(config)
    threading.Thread(target=server.run, daemon=True).start()
    global SELF_URL
    SELF_URL = f"http://127.0.0.1:{port}"
    return server, SELF_URL


def main() -> None:
    """Console mode (for developers): `uv run folder-sorter`."""
    port = _free_port(PORT)
    url = f"http://127.0.0.1:{port}"
    print(f"\n  Folder Sorter is running:  {url}\n  Close this window to stop it.\n")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
