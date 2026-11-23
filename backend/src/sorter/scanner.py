"""Scan step: only READS the disk. Nothing is moved or deleted here.

The result is a list of "units". A unit is one thing that will be moved as a whole:
a full project folder (with its .ai, fonts, jpg, etc.) or one item from an "Other" folder.
"""

from __future__ import annotations

import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from .config import JUNK_FILES, SKIP_DIR_NAMES, UNKNOWN_CUSTOMER, Rules, norm

KIND_CUSTOMER = "Customer"
KIND_OTHER = "Other"

LOOSE_FILES = "Loose Files"
FONT_CATEGORIES = {"font", "fonts"}

# Words that mean "this folder is a project", not a customer
PROJECT_WORDS = ("mock", "revision", "order", "oder", "comment", "(")


_BASE_STRIP = re.compile(
    r"\b(new|mock|mocks|mockup|mockups|revision|revisions|order|oder|addon|add on|comments?|asap|final|v\d+)\b"
    r"|#\s*\d+|\(.*?\)|[^a-z ]"
)


def project_base(name: str) -> str:
    """'Sabotage mock#4 asap' -> 'sabotage' (the name without mock/revision/order words)."""
    return " ".join(_BASE_STRIP.sub(" ", name.lower()).split())


_DMY = re.compile(r"^(\d{1,2})[-_.](\d{1,2})[-_.](\d{4})$")   # 02-08-2024 (day-month-year)
_YMD = re.compile(r"^(\d{4})[-_.](\d{1,2})[-_.](\d{1,2})$")   # 2024-08-02


def date_from_path(path: str) -> datetime | None:
    """Return the date in the nearest folder named like '02-08-2024' or '2024-08-02'."""
    for part in reversed(Path(path).parts):
        m = _DMY.match(part)
        if m:
            d, mth, y = int(m[1]), int(m[2]), int(m[3])
        elif m := _YMD.match(part):
            y, mth, d = int(m[1]), int(m[2]), int(m[3])
        else:
            continue
        try:
            return datetime(y, mth, d)
        except ValueError:
            continue
    return None


_HIDDEN_SYSTEM = 0x2 | 0x4  # FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM


def is_hidden_system(e: os.DirEntry) -> bool:
    """True for items that are BOTH hidden and system (Windows internals, or folders a
    USB virus hides). Normal hidden files are still scanned."""
    try:
        attrs = getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0)
    except OSError:
        return False
    return attrs & _HIDDEN_SYSTEM == _HIDDEN_SYSTEM


def lp(p: str | Path) -> str:
    """Add the \\\\?\\ prefix on Windows so paths longer than 260 characters work."""
    s = os.path.abspath(str(p))
    if os.name != "nt" or s.startswith("\\\\?\\"):
        return s
    if s.startswith("\\\\"):  # network path \\server\share\... -> \\?\UNC\server\share\...
        return "\\\\?\\UNC\\" + s[2:]
    return "\\\\?\\" + s


@dataclass
class Unit:
    kind: str            # Customer or Other
    group: str           # customer name, or the Other category
    name: str            # folder or file name
    source: str          # full current path
    is_dir: bool
    files: int
    size: int
    latest: datetime     # newest "modified" date of any file inside
    reason: str          # short explanation shown to the user

    @property
    def year(self) -> int:
        return self.latest.year

    @property
    def month(self) -> int:
        return self.latest.month


ProgressFn = Callable[[int, str], None]


class Scanner:
    def __init__(self, rules: Rules, exclude: list[Path], progress: ProgressFn | None = None):
        self.rules = rules
        self.exclude = {os.path.normcase(os.path.abspath(p)) for p in exclude}
        self.progress = progress or (lambda n, cur: None)
        self.units: list[Unit] = []
        self.errors: list[str] = []
        self._files_seen = 0

    # ---------- helpers ----------
    def _children(self, path: str) -> list[os.DirEntry]:
        try:
            with os.scandir(lp(path)) as it:
                out = []
                for e in it:
                    if e.name.lower() in SKIP_DIR_NAMES or is_hidden_system(e):
                        continue
                    if e.name.startswith("~$"):  # Office temporary lock files
                        continue
                    full = os.path.join(path, e.name)
                    if os.path.normcase(full) in self.exclude:
                        continue
                    out.append(e)
                return sorted(out, key=lambda e: e.name.lower())
        except OSError as ex:
            self.errors.append(f"{path}: {ex}")
            return []

    @staticmethod
    def _is_dir(e: os.DirEntry) -> bool:
        try:
            return e.is_dir(follow_symlinks=False)
        except OSError:
            return False

    def _stats(self, path: str, is_dir: bool) -> tuple[int, int, float]:
        """Return (file count, total size, newest modified time). Junk files are ignored."""
        if not is_dir:
            st = os.stat(lp(path))
            self._tick(path)
            return 1, st.st_size, st.st_mtime
        files = size = 0
        latest = 0.0
        stack = [path]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(lp(cur)) as it:
                    for e in it:
                        full = os.path.join(cur, e.name)
                        try:
                            if is_hidden_system(e) or e.name.startswith("~$"):
                                continue
                            if e.is_dir(follow_symlinks=False):
                                stack.append(full)
                                continue
                            if e.name.lower() in JUNK_FILES:
                                continue
                            st = e.stat(follow_symlinks=False)
                        except OSError as ex:
                            self.errors.append(f"{full}: {ex}")
                            continue
                        files += 1
                        size += st.st_size
                        latest = max(latest, st.st_mtime)
                        self._tick(full)
            except OSError as ex:
                self.errors.append(f"{cur}: {ex}")
        if latest == 0.0:  # empty folder: use the folder's own date
            try:
                latest = os.stat(lp(path)).st_mtime
            except OSError:
                latest = datetime.now().timestamp()
        return files, size, latest

    def _tick(self, current: str) -> None:
        self._files_seen += 1
        if self._files_seen % 200 == 0:
            self.progress(self._files_seen, current)

    def _add(self, kind: str, group: str, path: str, is_dir: bool, reason: str) -> None:
        files, size, latest = self._stats(path, is_dir)
        if is_dir and files == 0:
            return  # empty folder (or only junk / hidden system files): nothing to sort
        when = datetime.fromtimestamp(latest)
        # Fonts and downloaded files keep their original old date (e.g. a font from 1998).
        # If the item sits in a dated folder (e.g. '02-08-2024') and its files are much
        # older than that folder, the folder's date is the real work date.
        folder_date = date_from_path(os.path.dirname(path))
        if folder_date and when < folder_date - timedelta(days=31):
            when = folder_date
            reason = f"{reason} (date taken from folder name)"
        self.units.append(
            Unit(
                kind=kind,
                group=group,
                name=os.path.basename(path),
                source=path,
                is_dir=is_dir,
                files=files,
                size=size,
                latest=when,
                reason=reason,
            )
        )

    @staticmethod
    def _looks_like_project(name: str) -> bool:
        low = name.lower()
        return any(w in low for w in PROJECT_WORDS)

    def _has_structure_below(self, path: str, depth: int = 3) -> bool:
        """True if customers, a Customers folder or year folders exist below this folder.

        Used to detect "container" folders such as a designer's folder ('Sarim 2024').
        """
        if depth == 0:
            return False
        for e in self._children(path):
            if not self._is_dir(e):
                continue
            n = e.name.strip()
            if (
                self.rules.is_customer_container(n)
                or self.rules.known_customer(n)
                or (n.isdigit() and len(n) == 4)
                or n.lower().startswith("designing")
            ):
                return True
            if self._has_structure_below(os.path.join(path, e.name), depth - 1):
                return True
        return False

    def _children_are_grouping(self, path: str) -> bool:
        dirs = [e for e in self._children(path) if self._is_dir(e)]
        return bool(dirs) and all(self.rules.is_grouping(e.name) for e in dirs)

    # ---------- pre-pass: learn customer names ----------
    def learn_customers(self, root: str, depth: int = 6) -> None:
        """Add every folder found inside a 'Customer(s)' folder to the customer list.

        This lets us find the customer from a project name in places that have
        no customer folder (e.g. 'Designing 2024\\June\\21-06-2024\\<project>').
        """
        learned: dict[str, list[str]] = {}

        def visit(p: str, d: int) -> None:
            if d == 0:
                return
            for e in self._children(p):
                if not self._is_dir(e):
                    continue
                full = os.path.join(p, e.name)
                if self.rules.is_customer_container(e.name):
                    for c in self._children(full):
                        if (
                            self._is_dir(c)
                            and not self.rules.is_other(c.name)
                            and not self.rules.is_grouping(c.name)
                            and not self._looks_like_project(c.name)
                            and not self.rules.known_customer(c.name)
                        ):
                            canon = " ".join(c.name.split()).title()
                            learned.setdefault(canon, []).append(c.name)
                else:
                    visit(full, d - 1)

        visit(root, depth)
        if learned:
            merged = dict(self.rules.customers)
            for k, v in learned.items():
                merged.setdefault(k, v)
            self.rules = Rules(customers=merged, other_categories=self.rules.other_categories)

    # ---------- post-pass: same project name elsewhere ----------
    def _match_unknown_by_name(self) -> None:
        """If a project with no customer has the same base name as a project that
        does have one (e.g. 'Sabotage mock#4' vs 'Sabotage mock #2' under Big Kid),
        use that customer. The reason column tells the user to double-check it."""
        known: dict[str, Counter] = defaultdict(Counter)
        for u in self.units:
            if u.kind == KIND_CUSTOMER and u.group != UNKNOWN_CUSTOMER:
                b = project_base(u.name)
                if b:
                    known[b][u.group] += 1
        for u in self.units:
            if u.group != UNKNOWN_CUSTOMER or not u.is_dir:
                continue
            b = project_base(u.name)
            if b in known:
                u.group = known[b].most_common(1)[0][0]
                u.reason = f"Same project name found under '{u.group}' - please check"

    # ---------- walk ----------
    def scan(self, root: str) -> list[Unit]:
        root = os.path.abspath(root)
        self.learn_customers(root)
        self._walk_generic(root, is_root=True)
        self._match_unknown_by_name()
        self.progress(self._files_seen, "Scan complete")
        return self.units

    def _walk_generic(self, path: str, is_root: bool = False) -> None:
        """A folder we don't know yet: decide what each child is."""
        kids = self._children(path)
        # If known customers sit at this level (e.g. 2025\Ascend, 2025\Big Kid),
        # an unknown sibling folder is most likely a customer too (e.g. 2025\Ice Hockey).
        customer_level = any(self._is_dir(e) and self.rules.known_customer(e.name) for e in kids)
        r = self.rules
        for e in kids:
            full = os.path.join(path, e.name)
            if not self._is_dir(e):
                if is_root or e.name.lower() in JUNK_FILES:
                    continue  # leave files in the drive root alone (installers etc.)
                customer = self.rules.customer_in_text(e.name)
                if customer:  # e.g. 'Why so serious mockup (velocity sports).ai'
                    self._add(KIND_CUSTOMER, customer, full, False, "Customer found in file name")
                else:
                    self._add(KIND_OTHER, LOOSE_FILES, full, False, "Loose file outside customer folders")
                continue
            if r.is_customer_container(e.name):
                self._walk_customers(full)
            elif c := r.known_customer(e.name):
                self._walk_customer(full, c)
            elif r.is_other(e.name):
                self._walk_other(full, " ".join(e.name.split()).title())
            elif r.is_grouping(e.name) or self._has_structure_below(full):
                self._walk_generic(full)
            elif not self._looks_like_project(e.name) and (customer_level or self._children_are_grouping(full)):
                # e.g. 2024\Acme\June\<project>  ->  'Acme' is a customer
                self._walk_customer(full, r.canonical_customer(e.name))
            else:
                self._add_project(full, e.name)

    def _walk_customers(self, path: str) -> None:
        """A 'Customer' / 'Customers' folder: every child folder is a customer."""
        r = self.rules
        for e in self._children(path):
            full = os.path.join(path, e.name)
            if not self._is_dir(e):
                if e.name.lower() not in JUNK_FILES:
                    self._add(KIND_CUSTOMER, UNKNOWN_CUSTOMER, full, False, "Loose file in Customers folder")
                continue
            if r.is_other(e.name):
                self._walk_other(full, " ".join(e.name.split()).title())
            elif self._looks_like_project(e.name) and not r.known_customer(e.name):
                self._add_project(full, e.name)  # a project placed directly in Customers
            else:
                self._walk_customer(full, r.canonical_customer(e.name))

    def _walk_customer(self, path: str, customer: str) -> None:
        """A customer's folder: every child folder is one project (moved as a whole)."""
        for e in self._children(path):
            full = os.path.join(path, e.name)
            if not self._is_dir(e):
                if e.name.lower() not in JUNK_FILES:
                    self._add(KIND_CUSTOMER, customer, full, False, f"Loose file in '{customer}' folder")
                continue
            if self.rules.is_grouping(e.name):
                self._walk_customer(full, customer)  # e.g. Order / 2025 / June folders
            else:
                self._add(KIND_CUSTOMER, customer, full, True, f"From customer folder: {os.path.basename(path)}")

    def _walk_other(self, path: str, category: str) -> None:
        """A non-customer folder (Practice, Fonts...): every child is moved as one item.

        A fonts folder is kept whole. If it sits in a dated folder, it gets that date
        in its name, e.g. 'Fonts (02-08-2024)', so fonts of different days don't mix.
        """
        if norm(category) in FONT_CATEGORIES:
            files, size, latest = self._stats(path, True)
            if files == 0:
                return
            parent = os.path.basename(os.path.dirname(path))
            self._add(KIND_OTHER, category, path, True, "Fonts folder (kept whole)")
            if self.rules.is_grouping(parent):
                self.units[-1].name = f"{os.path.basename(path)} ({parent})"
            return
        for e in self._children(path):
            if e.name.lower() in JUNK_FILES:
                continue
            full = os.path.join(path, e.name)
            self._add(KIND_OTHER, category, full, self._is_dir(e), f"Other category: {category}")

    def _add_project(self, full: str, name: str) -> None:
        customer = self.rules.customer_in_text(name)
        if customer:
            self._add(KIND_CUSTOMER, customer, full, True, "Customer found in project name")
        else:
            self._add(KIND_CUSTOMER, UNKNOWN_CUSTOMER, full, True, "Customer not found - please fill in")


def scan(root: str, rules: Rules, exclude: list[Path], progress: ProgressFn | None = None) -> Scanner:
    s = Scanner(rules, exclude, progress)
    s.scan(root)
    return s
