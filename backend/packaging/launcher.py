"""Entry point for the Windows .exe (built with PyInstaller).

The .exe has no console window. It runs in the background with an icon next to the clock.
Inside the .exe, the built UI is unpacked to a temporary folder (sys._MEIPASS).
settings.json and the error log are kept next to the .exe.
"""

import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    app_dir = Path(sys.executable).resolve().parent
    os.environ.setdefault("SORTER_UI_DIR", str(Path(sys._MEIPASS) / "ui"))  # type: ignore[attr-defined]
    os.environ.setdefault("SORTER_APP_DIR", str(app_dir))
    # A windowed app has no console: send output to a log file, created only when
    # something is actually written (normally never, so no extra file appears).
    class _LazyLog:
        def __init__(self, path: Path):
            self.path, self.fh = path, None

        def write(self, text: str) -> int:
            if text.strip():
                if self.fh is None:
                    self.fh = open(self.path, "a", encoding="utf-8")  # noqa: SIM115
                self.fh.write(text)
                self.fh.flush()
            return len(text)

        def flush(self) -> None:
            if self.fh:
                self.fh.flush()

        def isatty(self) -> bool:
            return False

    if sys.stdout is None or sys.stderr is None:
        log = _LazyLog(app_dir / "folder_sorter.log")
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log

from sorter.tray import _message, run  # noqa: E402  (env must be set first)

if __name__ == "__main__":
    try:
        run()
    except Exception as ex:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        _message(f"Folder Sorter could not start:\n\n{ex}")
