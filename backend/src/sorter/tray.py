"""Windows app mode: no black window, just an icon next to the clock.

- Starting the app opens the browser.
- Starting it again while it runs only opens the browser (no second copy).
- Tray menu: Open, Start with Windows, Quit.
"""

from __future__ import annotations

import ctypes
import os
import sys
import time
import webbrowser

import pystray
from PIL import Image, ImageDraw

from sorter import server

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "Folder Sorter"


def _message(text: str) -> None:
    """Show a simple Windows message box (there is no console to print to)."""
    if os.name == "nt":
        ctypes.windll.user32.MessageBoxW(None, text, "Folder Sorter", 0x40)


def _icon_image() -> Image.Image:
    """Draw a simple folder icon, so no image file is needed."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 12, 30, 24), radius=4, fill=(124, 58, 237))
    d.rounded_rectangle((4, 18, 60, 54), radius=6, fill=(124, 58, 237))
    d.rectangle((14, 30, 50, 34), fill=(255, 255, 255))
    d.rectangle((14, 39, 40, 43), fill=(255, 255, 255))
    return img


# ---- "Start with Windows" (per-user registry entry, no admin needed) ----
def _exe_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    return f'"{sys.executable}" -m sorter.tray --background'


def autostart_enabled() -> bool:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def set_autostart(on: bool) -> None:
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, _exe_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except OSError:
                pass


_MUTEX = None  # kept for the whole life of the process


def _first_copy() -> bool:
    """True if no other copy of the app is running or starting (Windows named mutex)."""
    global _MUTEX
    if os.name != "nt":
        return True
    _MUTEX = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\FolderSorterSingleInstance")
    return ctypes.windll.kernel32.GetLastError() != 183  # 183 = ERROR_ALREADY_EXISTS


def _show_running_copy() -> None:
    """Another copy is running (or still starting): ask it to show the page, then exit."""
    import urllib.request

    for _ in range(40):  # wait up to ~20 s for the other copy to be ready
        url = server.find_running()
        if url:
            req = urllib.request.Request(url + "/api/show", data=b"{}", method="POST")
            try:
                urllib.request.urlopen(req, timeout=2).close()
            except OSError:
                pass
            return
        time.sleep(0.5)


def run() -> None:
    background = "--background" in sys.argv  # started by Windows at login: don't open the browser

    if not _first_copy():
        if not background:
            _show_running_copy()
        return

    srv, url = server.start_server()
    for _ in range(100):  # wait until the server is ready (max ~10 s)
        if srv.started:
            break
        time.sleep(0.1)
    else:
        _message("Folder Sorter could not start. Please restart the computer and try again.")
        return

    if not background:
        server.open_browser()

    def on_open(icon, item):
        webbrowser.open(url)

    def on_autostart(icon, item):
        set_autostart(not autostart_enabled())

    def on_quit(icon, item):
        if server.JOB.state in ("scanning", "sorting", "undoing", "cleaning"):
            _message("A task is still running. Please wait until it is finished, then quit.")
            return
        srv.should_exit = True
        icon.stop()

    icon = pystray.Icon(
        "folder-sorter",
        _icon_image(),
        f"Folder Sorter - {url}",
        menu=pystray.Menu(
            pystray.MenuItem("Open Folder Sorter", on_open, default=True),
            pystray.MenuItem("Start with Windows", on_autostart, checked=lambda item: autostart_enabled()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", on_quit),
        ),
    )
    icon.run()


if __name__ == "__main__":
    run()
