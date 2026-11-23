"""Sort (move) and Undo. Nothing is ever deleted.

Every move is written to a CSV log right after it happens, so Undo works even if
the app or the computer stops in the middle of a sort.
"""

from __future__ import annotations

import csv
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Callable

from .plan import Row, read_plan, safe_name, write_status
from .scanner import lp

ProgressFn = Callable[[int, int, str], None]
LOG_HEADERS = ["time", "source", "destination"]


def unique_path(parent: str, name: str) -> str:
    """Return a free path: 'logo.ai' -> 'logo (1).ai', 'Project' -> 'Project (1)'."""
    name = safe_name(name)
    cand = os.path.join(parent, name)
    if not os.path.exists(lp(cand)):
        return cand
    stem, ext = os.path.splitext(name)
    if os.path.isdir(lp(cand)):  # folder names have no extension ("Mock v1.2" stays whole)
        stem, ext = name, ""
    i = 1
    while True:
        cand = os.path.join(parent, f"{stem} ({i}){ext}")
        if not os.path.exists(lp(cand)):
            return cand
        i += 1


def _same_drive(a: str, b: str) -> bool:
    return os.path.splitdrive(os.path.abspath(a))[0].lower() == os.path.splitdrive(os.path.abspath(b))[0].lower()


def _move(src: str, dst: str) -> None:
    os.makedirs(lp(os.path.dirname(dst)), exist_ok=True)
    if _same_drive(src, dst):
        os.rename(lp(src), lp(dst))  # same drive: instant, no copying
    else:
        shutil.move(lp(src), lp(dst))  # other drive: copy, then remove the original


def is_inside(child: str, parent: str) -> bool:
    c = os.path.normcase(os.path.abspath(child))
    p = os.path.normcase(os.path.abspath(parent)).rstrip("\\/")
    return c == p or c.startswith(p + os.sep)


def sort_from_plan(xlsx: Path, output: str, log_file: Path, progress: ProgressFn | None = None) -> dict:
    progress = progress or (lambda d, t, c: None)
    rows: list[Row] = [r for r in read_plan(xlsx) if r.move and not r.status.lower().startswith("moved")]
    # Deepest items first, so a nested item is moved before its parent folder
    rows.sort(key=lambda r: -r.source.count(os.sep))

    statuses: dict[int, tuple[str, str]] = {}
    moved = skipped = failed = 0
    new_log = not log_file.exists()
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with open(log_file, "a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new_log:
            w.writerow(LOG_HEADERS)
        for i, r in enumerate(rows, start=1):
            progress(i, len(rows), r.name)
            if not os.path.exists(lp(r.source)):
                statuses[r.row] = ("Skipped: not found", "")
                skipped += 1
                continue
            if is_inside(r.source, output):
                statuses[r.row] = ("Skipped: already in Sorted", "")
                skipped += 1
                continue
            parent = r.target_parent(output)
            if is_inside(parent, r.source):
                statuses[r.row] = ("Skipped: cannot move into itself", "")
                skipped += 1
                continue
            dst = unique_path(parent, r.name)
            try:
                _move(r.source, dst)
            except OSError as ex:
                statuses[r.row] = (f"Error: {ex.strerror or ex}", "")
                failed += 1
                continue
            w.writerow([datetime.now().isoformat(timespec="seconds"), r.source, dst])
            fh.flush()
            os.fsync(fh.fileno())
            statuses[r.row] = ("Moved", dst)
            moved += 1

    saved_to = write_status(xlsx, statuses)
    return {"moved": moved, "skipped": skipped, "failed": failed, "excel": str(saved_to)}


def undo(log_file: Path, output: str, progress: ProgressFn | None = None) -> dict:
    """Read the log backwards and move every item back to where it was."""
    progress = progress or (lambda d, t, c: None)
    if not log_file.exists():
        return {"restored": 0, "skipped": 0, "failed": 0, "problems": ["Nothing to undo"]}
    with open(log_file, newline="", encoding="utf-8") as fh:
        entries = list(csv.DictReader(fh))
    restored = skipped = failed = 0
    problems: list[str] = []
    for i, e in enumerate(reversed(entries), start=1):
        src, dst = e["source"], e["destination"]
        progress(i, len(entries), os.path.basename(src))
        if not os.path.exists(lp(dst)):
            skipped += 1
            problems.append(f"Not found: {dst}")
            continue
        if os.path.exists(lp(src)):
            skipped += 1
            problems.append(f"Original place is not empty: {src}")
            continue
        try:
            _move(dst, src)
            restored += 1
        except OSError as ex:
            failed += 1
            problems.append(f"{dst}: {ex}")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log_file.rename(log_file.with_name(f"{log_file.stem}_undone_{stamp}{log_file.suffix}"))
    _remove_empty_output_dirs(output, entries)
    return {"restored": restored, "skipped": skipped, "failed": failed, "problems": problems[:50]}


def _remove_empty_output_dirs(output: str, entries: list[dict]) -> None:
    """After Undo, remove the Year/Customer/Month folders that are now EMPTY.

    Only empty folders, and only inside the Sorted output. os.rmdir fails on
    any folder that still has something in it, so no file can be lost.
    """
    dirs = set()
    out = os.path.normcase(os.path.abspath(output))
    for e in entries:
        d = os.path.dirname(e["destination"])
        while is_inside(d, output) and os.path.normcase(os.path.abspath(d)) != out:
            dirs.add(d)
            d = os.path.dirname(d)
    for d in sorted(dirs, key=lambda p: -p.count(os.sep)):
        try:
            os.rmdir(lp(d))
        except OSError:
            pass


def cleanup_empty_folders(log_file: Path, source_root: str) -> dict:
    """'Done' step: remove the OLD folders that became empty after the sort.

    Only folders that held a moved item (and their parents, up to the scanned
    folder) are checked. A folder is removed only if it is empty or holds nothing
    but Windows junk files (Thumbs.db, desktop.ini). Real files are never touched.
    Undo still works afterwards: it re-creates the folders it needs.
    """
    from .config import JUNK_FILES

    if not log_file.exists():
        return {"removed": 0, "kept": 0}
    with open(log_file, newline="", encoding="utf-8") as fh:
        entries = list(csv.DictReader(fh))

    root = os.path.normcase(os.path.abspath(source_root))
    dirs: set[str] = set()
    for e in entries:
        d = os.path.dirname(e["source"])
        while is_inside(d, source_root) and os.path.normcase(os.path.abspath(d)) != root:
            dirs.add(d)
            d = os.path.dirname(d)

    removed = kept = 0
    for d in sorted(dirs, key=lambda p: -p.count(os.sep)):  # deepest first
        if not os.path.isdir(lp(d)):
            continue
        try:
            names = os.listdir(lp(d))
        except OSError:
            kept += 1
            continue
        if any(n.lower() not in JUNK_FILES for n in names):
            kept += 1
            continue
        try:
            for n in names:
                os.remove(lp(os.path.join(d, n)))  # only Thumbs.db / desktop.ini
            os.rmdir(lp(d))
            removed += 1
        except OSError:
            kept += 1
    return {"removed": removed, "kept": kept}
