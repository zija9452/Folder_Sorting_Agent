"""Excel plan: the result of a scan.

The user can review it and fix the customer, year or month. The Sort step then
moves everything exactly as written in this file.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from .config import MONTH_NAMES, OTHER_FOLDER, UNKNOWN_CUSTOMER
from .scanner import KIND_CUSTOMER, KIND_OTHER, Unit

SHEET = "Plan"
H_NO = "No"
H_MOVE = "Move? (Yes/No)"
H_KIND = "Type (Customer/Other)"
H_GROUP = "Customer / Category"
H_YEAR = "Year"
H_MONTH = "Month (1-12)"
H_NAME = "Folder / File name"
H_FILES = "Files"
H_SIZE = "Size (MB)"
H_DATE = "Last modified"
H_SOURCE = "Current location"
H_TARGET = "New location"
H_REASON = "How it was detected"
H_STATUS = "Status"
HEADERS = [H_NO, H_MOVE, H_KIND, H_GROUP, H_YEAR, H_MONTH, H_NAME, H_FILES, H_SIZE,
           H_DATE, H_SOURCE, H_TARGET, H_REASON, H_STATUS]
COL = {h: i + 1 for i, h in enumerate(HEADERS)}
EDITABLE = (H_MOVE, H_KIND, H_GROUP, H_YEAR, H_MONTH)

YELLOW = PatternFill("solid", fgColor="FFF3B0")
HEADER_FILL = PatternFill("solid", fgColor="1F2937")
EDITABLE_FILL = PatternFill("solid", fgColor="E8F1FF")


def month_folder(m: int) -> str:
    return f"{m:02d}-{MONTH_NAMES[m - 1]}"


def safe_name(s: str) -> str:
    """Remove characters Windows does not allow in folder names."""
    bad = '<>:"/\\|?*'
    s = "".join("_" if ch in bad else ch for ch in str(s)).strip().rstrip(".")
    return s or "_"


def target_dir(output: str, kind: str, group: str, year: int, month: int) -> str:
    """Customer -> Year\\Customer\\MM-Month      Other -> Year\\Other\\Category"""
    if kind == KIND_OTHER:
        return os.path.join(output, str(year), OTHER_FOLDER, safe_name(group))
    return os.path.join(output, str(year), safe_name(group or UNKNOWN_CUSTOMER), month_folder(month))


@dataclass
class Row:
    row: int
    no: int
    move: bool
    kind: str
    group: str
    year: int
    month: int
    name: str
    source: str
    status: str

    def target_parent(self, output: str) -> str:
        return target_dir(output, self.kind, self.group, self.year, self.month)


def write_plan(xlsx: Path, units: list[Unit], output: str, source_root: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    ws.append(HEADERS)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEADER_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[1].height = 32

    # Unknown customers first, so they are easy to find and fix
    units = sorted(units, key=lambda u: (u.group != UNKNOWN_CUSTOMER, u.kind, u.group.lower(), u.latest))
    for i, u in enumerate(units, start=1):
        ws.append([
            i, "Yes", u.kind, u.group, u.year, u.month, u.name, u.files,
            round(u.size / 1_048_576, 1),
            u.latest.strftime("%Y-%m-%d"),
            u.source,
            os.path.join(target_dir(output, u.kind, u.group, u.year, u.month), u.name),
            u.reason,
            "",
        ])
        r = ws.max_row
        if u.group == UNKNOWN_CUSTOMER:
            for c in ws[r]:
                c.fill = YELLOW
        else:
            for h in EDITABLE:
                ws.cell(r, COL[h]).fill = EDITABLE_FILL

    last = max(ws.max_row, 2)
    dv_yes = DataValidation(type="list", formula1='"Yes,No"', allow_blank=False)
    dv_kind = DataValidation(type="list", formula1='"Customer,Other"', allow_blank=False)
    ws.add_data_validation(dv_yes)
    ws.add_data_validation(dv_kind)
    dv_yes.add(f"B2:B{last}")
    dv_kind.add(f"C2:C{last}")

    widths = [6, 10, 12, 22, 7, 8, 45, 7, 10, 13, 70, 70, 34, 18]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{ws.cell(1, len(HEADERS)).column_letter}{last}"

    _write_summary(wb, units, output, source_root)
    _write_help(wb)

    xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(xlsx)


def _write_summary(wb: Workbook, units: list[Unit], output: str, source_root: str) -> None:
    sm = wb.create_sheet("Summary")
    sm.append(["Scanned folder", source_root])
    sm.append(["Sorted output", output])
    sm.append(["Total items", len(units)])
    sm.append(["Customer not found (yellow rows)", sum(u.group == UNKNOWN_CUSTOMER for u in units)])
    sm.append([])
    sm.append(["Year", "Customer projects", "Other"])
    for y in sorted({u.year for u in units}):
        sm.append([
            y,
            sum(u.year == y and u.kind == KIND_CUSTOMER for u in units),
            sum(u.year == y and u.kind == KIND_OTHER for u in units),
        ])
    sm.append([])
    sm.append(["Customer", "Projects"])
    counts: dict[str, int] = {}
    for u in units:
        if u.kind == KIND_CUSTOMER:
            counts[u.group] = counts.get(u.group, 0) + 1
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        sm.append([k, v])
    sm.column_dimensions["A"].width = 34
    sm.column_dimensions["B"].width = 60


def _write_help(wb: Workbook) -> None:
    hp = wb.create_sheet("Help")
    for line in [
        "How to use this file:",
        "",
        "1. Each row in the 'Plan' sheet is one project folder (or one 'Other' item).",
        "2. You can change the blue cells: Move?, Type, Customer / Category, Year, Month.",
        "3. Yellow rows have no customer. Type the correct customer name in 'Customer / Category'.",
        "4. To leave something where it is, set 'Move?' to 'No'.",
        "5. Type 'Customer' goes to Year\\Customer\\Month\\Project.  Type 'Other' goes to Year\\Other\\Category\\...",
        "6. SAVE and CLOSE Excel, then press 'Sort' in the app.",
        "",
        "No file is ever deleted. If something looks wrong, press 'Undo' in the app to put everything back.",
    ]:
        hp.append([line])
    hp.column_dimensions["A"].width = 110


def _to_int(v, default: int) -> int:
    try:
        return int(float(str(v).strip()))
    except (TypeError, ValueError):
        return default


def read_plan(xlsx: Path) -> list[Row]:
    wb = load_workbook(xlsx)
    ws = wb[SHEET]
    rows: list[Row] = []
    for r in range(2, ws.max_row + 1):
        src = ws.cell(r, COL[H_SOURCE]).value
        if not src:
            continue
        kind_raw = str(ws.cell(r, COL[H_KIND]).value or KIND_CUSTOMER).strip().lower()
        month = _to_int(ws.cell(r, COL[H_MONTH]).value, 1)
        rows.append(Row(
            row=r,
            no=_to_int(ws.cell(r, COL[H_NO]).value, r - 1),
            move=str(ws.cell(r, COL[H_MOVE]).value or "Yes").strip().lower().startswith("y"),
            kind=KIND_OTHER if kind_raw.startswith("o") else KIND_CUSTOMER,
            group=str(ws.cell(r, COL[H_GROUP]).value or UNKNOWN_CUSTOMER).strip(),
            year=_to_int(ws.cell(r, COL[H_YEAR]).value, 1900),
            month=min(max(month, 1), 12),
            name=str(ws.cell(r, COL[H_NAME]).value or os.path.basename(src)),
            source=str(src),
            status=str(ws.cell(r, COL[H_STATUS]).value or ""),
        ))
    return rows


def write_status(xlsx: Path, statuses: dict[int, tuple[str, str]]) -> Path:
    """Write row -> (status, final path). If Excel has the file open, save to a copy instead."""
    wb = load_workbook(xlsx)
    ws = wb[SHEET]
    for r, (status, final) in statuses.items():
        ws.cell(r, COL[H_STATUS]).value = status
        if final:
            ws.cell(r, COL[H_TARGET]).value = final
    try:
        wb.save(xlsx)
        return xlsx
    except PermissionError:
        alt = xlsx.with_name(xlsx.stem + "_status.xlsx")
        wb.save(alt)
        return alt


def is_locked(xlsx: Path) -> bool:
    """True if the file is open in Excel (Windows locks open files)."""
    if not xlsx.exists():
        return False
    if xlsx.with_name("~$" + xlsx.name).exists():
        return True
    try:
        with open(xlsx, "r+b"):
            return False
    except PermissionError:
        return True
