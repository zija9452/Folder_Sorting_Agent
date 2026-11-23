"""Build 'Folder Sorter.exe'.

Usage (from the backend folder):   uv run python packaging/build.py
Result:                            <project>/dist/Folder Sorter.exe
"""

import shutil
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
FRONTEND = ROOT / "frontend"
UI_OUT = FRONTEND / "out"
DIST = ROOT / "dist"
BUILD = BACKEND / "build"


def run(cmd: list[str], cwd: Path) -> None:
    print(">", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True, shell=(sys.platform == "win32" and cmd[0] == "npm"))


def main() -> None:
    # 1. Build the UI (static files in frontend/out)
    if not (FRONTEND / "node_modules").exists():
        run(["npm", "install"], FRONTEND)
    run(["npm", "run", "build"], FRONTEND)
    if not (UI_OUT / "index.html").exists():
        sys.exit("UI build failed: frontend/out/index.html is missing")

    # 2. Pack Python + code + libraries + UI into one .exe
    shutil.rmtree(BUILD, ignore_errors=True)
    run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean", "--onefile", "--windowed",
            "--name", "Folder Sorter",
            "--paths", str(BACKEND / "src"),
            "--add-data", f"{UI_OUT};ui",
            "--collect-submodules", "uvicorn",
            "--collect-submodules", "sorter",
            "--collect-submodules", "pystray",
            "--distpath", str(DIST),
            "--workpath", str(BUILD),
            "--specpath", str(BUILD),
            str(BACKEND / "packaging" / "launcher.py"),
        ],
        BACKEND,
    )
    exe = DIST / "Folder Sorter.exe"
    print(f"\nDone: {exe}  ({exe.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
