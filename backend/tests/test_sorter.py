"""End-to-end test on a fake drive that copies the real folder layout."""

import os
import time
from datetime import datetime
from pathlib import Path

from sorter.config import Rules
from sorter.mover import sort_from_plan, undo
from sorter.plan import read_plan, write_plan
from sorter.scanner import scan


def make(root: Path, rel: str, when: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x")
    t = time.mktime(datetime.strptime(when, "%Y-%m-%d").timetuple())
    os.utime(p, (t, t))


def build(src: Path) -> None:
    make(src, "Install WD.exe", "2025-03-10")  # drive root file: must be left alone
    make(src, "Sarim 2024/Customers/Velocity/BOMBERS FALL - NEW MOCK/bombers.ai", "2024-06-03")
    make(src, "Sarim 2024/Customers/Velocity/BOMBERS FALL - NEW MOCK/mock.jpg", "2024-06-20")
    make(src, "Sarim 2024/Customers/Velocity/BOMBERS FALL - NEW MOCK/Font/a.ttf", "1998-01-01")
    make(src, "Sarim 2024/Customers/Velocity/BOMBERS FALL - NEW MOCK/Thumbs.db", "2026-01-01")
    make(src, "Sarim 2024/Customers/Big kid/Bandits mock #1 (Big Kid Sunga)/b.ai", "2024-03-02")
    make(src, "Sarim 2024/3D/TROVVO 3D Sarim/t.ai", "2025-02-01")
    make(src, "Old Designers/A.Wasay/Customer/BIG KID/Order/Bearbies Order/x.ai", "2023-10-01")
    make(src, "Old Designers/A.Wasay/patterns/p1.ai", "2022-05-05")
    make(src, "Old Designers/Abdullah 2024/Customer/VELOCITY SPORTS/Proj A/a.ai", "2024-01-15")
    make(src, "Old Designers/Abdullah 2024/Customer/Family Cruise Mockup (Erin)/f.ai", "2024-02-01")
    make(src, "Old Designers/Abdullah 2024/Practice/3D Mockups/m.psd", "2024-04-04")
    make(src, "Old Designers/Kabir 2024 -2025/2025/Velocity Sprots/SJ A's/s.ai", "2025-05-05")
    make(src, "Old Designers/Kabir 2024 -2025/2025/Ice  Hockey/Puck mock/p.ai", "2025-07-07")
    make(src, "Old Designers/Kabir 2024 -2025/Designing 2024/June/21-06-2024/BASHERS mock #1 (Big Kid SUnga)/b.ai", "2024-06-21")
    make(src, "Old Designers/Kabir 2024 -2025/Designing 2024/June/21-06-2024/HARVEST HITTERS - NEW MOCK/h.ai", "2024-06-21")
    make(src, "Old Designers/Kabir 2024 -2025/Designing 2024/June/21-06-2024/loose.jpg", "2024-06-21")
    make(src, "Sarim 2024/Customers/Big kid/Sabotage mock #2/s.ai", "2024-05-01")
    make(src, "Old Designers/Kabir 2024 -2025/Designing 2024/May/07-05-2024/Sabotage mock#4 asap/s.ai", "2024-05-07")
    # Same project name twice for the same customer + month -> "(1)"
    make(src, "Sarim 2024/Customers/Big kid/Same Name/1.ai", "2024-03-10")
    make(src, "Old Designers/Abdullah 2024/Customer/BIG KID/Same Name/2.ai", "2024-03-11")


def by_name(units):
    return {u.name: u for u in units}


def test_scan_sort_undo(tmp_path: Path):
    src = tmp_path / "F"
    out = src / "Sorted"
    build(src)
    s = scan(str(src), Rules(), exclude=[out])
    u = by_name(s.units)

    # Project folders are kept whole, dated by their newest real file (Thumbs.db ignored)
    p = u["BOMBERS FALL - NEW MOCK"]
    assert (p.kind, p.group, p.year, p.month, p.files) == ("Customer", "Velocity Sports", 2024, 6, 3)
    assert u["Bandits mock #1 (Big Kid Sunga)"].group == "Big Kid"
    assert u["Bearbies Order"].group == "Big Kid"           # 'Order' grouping folder is skipped
    assert u["SJ A's"].group == "Velocity Sports"           # misspelt 'Velocity Sprots'
    assert u["Puck mock"].group == "Ice Hockey"             # unknown customer next to known ones
    assert u["BASHERS mock #1 (Big Kid SUnga)"].group == "Big Kid"   # from the project name
    assert u["HARVEST HITTERS - NEW MOCK"].group == "Unknown Customer"
    assert u["Family Cruise Mockup (Erin)"].group == "Unknown Customer"
    assert u["TROVVO 3D Sarim"].kind == "Other" and u["TROVVO 3D Sarim"].group == "3D"
    assert u["p1.ai"].kind == "Other" and u["p1.ai"].group == "Patterns"
    assert u["3D Mockups"].group == "Practice"
    assert "Install WD.exe" not in u
    assert (u["loose.jpg"].kind, u["loose.jpg"].group) == ("Other", "Loose Files")
    assert u["Sabotage mock#4 asap"].group == "Big Kid"     # same project name under Big Kid

    xlsx = out / "_sorting" / "plan.xlsx"
    write_plan(xlsx, s.units, str(out), str(src))
    rows = read_plan(xlsx)
    assert len(rows) == len(s.units)

    log = out / "_sorting" / "log.csv"
    res = sort_from_plan(xlsx, str(out), log)
    assert res["failed"] == 0 and res["moved"] == len(s.units)

    assert (out / "2024/Velocity Sports/06-June/BOMBERS FALL - NEW MOCK/Font/a.ttf").exists()
    assert (out / "2025/Other/3D/TROVVO 3D Sarim/t.ai").exists()
    assert (out / "2022/Other/Patterns/p1.ai").exists()
    same = sorted(p.name for p in (out / "2024/Big Kid/03-March").iterdir())
    assert same == ["Bandits mock #1 (Big Kid Sunga)", "Same Name", "Same Name (1)"]
    assert (out / "2024/Other/Loose Files/loose.jpg").exists()
    assert (src / "Install WD.exe").exists()

    # Sorting again does nothing (already moved)
    assert sort_from_plan(xlsx, str(out), log)["moved"] == 0

    # "Done": old folders that are now empty (or only hold Thumbs.db) are removed
    from sorter.mover import cleanup_empty_folders
    c = cleanup_empty_folders(log, str(src))
    assert c["removed"] > 0
    assert not (src / "Sarim 2024").exists()
    assert (src / "Install WD.exe").exists() and out.exists()

    # Undo puts everything back and removes only the empty Sorted folders
    r = undo(log, str(out))
    assert r["restored"] == len(s.units) and r["failed"] == 0
    assert (src / "Sarim 2024/Customers/Velocity/BOMBERS FALL - NEW MOCK/Font/a.ttf").exists()
    assert not (out / "2024").exists()


def test_excel_edits_are_used(tmp_path: Path):
    from openpyxl import load_workbook

    from sorter.plan import COL, H_GROUP, H_MOVE, H_NAME

    src = tmp_path / "F"
    out = src / "Sorted"
    build(src)
    s = scan(str(src), Rules(), exclude=[out])
    xlsx = out / "_sorting" / "plan.xlsx"
    write_plan(xlsx, s.units, str(out), str(src))

    # The user types a customer in a yellow row and says "No" for another row
    wb = load_workbook(xlsx)
    ws = wb["Plan"]
    for r in range(2, ws.max_row + 1):
        name = ws.cell(r, COL[H_NAME]).value
        if name == "HARVEST HITTERS - NEW MOCK":
            ws.cell(r, COL[H_GROUP]).value = "Fat Boy"
        if name == "p1.ai":
            ws.cell(r, COL[H_MOVE]).value = "No"
    wb.save(xlsx)

    sort_from_plan(xlsx, str(out), out / "_sorting" / "log.csv")
    assert (out / "2024/Fat Boy/06-June/HARVEST HITTERS - NEW MOCK/h.ai").exists()
    assert (src / "Old Designers/A.Wasay/patterns/p1.ai").exists()  # left where it was

    from sorter.mover import cleanup_empty_folders
    cleanup_empty_folders(out / "_sorting" / "log.csv", str(src))
    assert (src / "Old Designers/A.Wasay/patterns/p1.ai").exists()  # folder with a real file is kept


def test_month_folders_inside_customer(tmp_path: Path):
    r"""Customer\<month or date>\<project>: month folders are opened, each project is sorted by its own date."""
    src = tmp_path / "F"
    make(src, "Customers/Acme/June/Hawks mock/h.ai", "2024-06-03")
    make(src, "Customers/Acme/06 July 2024/Eagles order/e.ai", "2024-07-09")
    make(src, "Customers/Acme/2025/01-01-2025/Lions/l.ai", "2025-01-01")
    make(src, "Customers/Acme/June/notes.pdf", "2024-06-30")
    u = by_name(scan(str(src), Rules(), exclude=[src / "Sorted"]).units)
    assert set(u) == {"Hawks mock", "Eagles order", "Lions", "notes.pdf"}
    assert all(x.group == "Acme" for x in u.values())
    assert (u["Eagles order"].year, u["Eagles order"].month) == (2024, 7)


def test_old_font_in_dated_folder_uses_folder_date(tmp_path: Path):
    src = tmp_path / "F"
    make(src, "Kabir/Designing 2024/Auguest/02-08-2024/Fonts/Avgardd.ttf", "1998-01-01")
    make(src, "Kabir/Designing 2024/Auguest/02-08-2024/Hawks mock (Big Kid Sunga)/h.ai", "2024-08-02")
    make(src, "Kabir/Designing 2024/Auguest/02-08-2024/Why so serious mockup (velocity sports).ai", "2024-08-02")
    u = by_name(scan(str(src), Rules(), exclude=[src / "Sorted"]).units)
    fonts = u["Fonts (02-08-2024)"]                       # the whole fonts folder, one item
    assert (fonts.kind, fonts.is_dir, fonts.year, fonts.month) == ("Other", True, 2024, 8)
    assert (u["Hawks mock (Big Kid Sunga)"].year, u["Hawks mock (Big Kid Sunga)"].month) == (2024, 8)
    assert u["Why so serious mockup (velocity sports).ai"].group == "Velocity Sports"


def test_hidden_system_folders_and_lock_files_are_skipped(tmp_path: Path):
    import ctypes

    src = tmp_path / "F"
    make(src, "Customers/Acme/Real project/r.ai", "2024-05-05")
    make(src, "Customers/Acme/~$report.xlsx", "2024-05-05")
    make(src, "Designer/USB Drive/hidden project/h.ai", "2024-05-05")
    ctypes.windll.kernel32.SetFileAttributesW(str(src / "Designer" / "USB Drive"), 0x2 | 0x4)
    names = {u.name for u in scan(str(src), Rules(), exclude=[src / "Sorted"]).units}
    assert names == {"Real project"}
