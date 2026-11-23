"""Rules that decide what each folder is (customer, project, grouping or other).

These are the defaults. They can be changed in `settings.json` (in the app folder)
without touching the code, e.g. to add a new customer or a new "Other" category.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

# Clean customer name -> other spellings used in folder names
DEFAULT_CUSTOMERS: dict[str, list[str]] = {
    "Big Kid": ["big kid", "bigkid", "big kid sunga", "big kid aaron"],
    "Velocity Sports": ["velocity sports", "velocity", "velocity sprots"],
    "Fat Boy": ["fat boy", "fatboy", "fad boy"],
    "Torvvo": ["torvvo", "trovvo"],
    "Ascend": ["ascend"],
    "Locals": ["locals", "local", "local ahsan"],
    "Red Coat": ["red coat", "redcoat"],
    "Moet City": ["moet city"],
    "Joe": ["joe"],
    "Dustin": ["dustin"],
    "Xtreme": ["xtreme"],
    "J&S": ["j&s", "j&s mockup", "j & s"],
}

# These folders are not customer work -> Year\Other\<category>
DEFAULT_OTHER_CATEGORIES: list[str] = [
    "practice", "practice2", "test", "ui design", "patterns", "pattern", "patten",
    "vector", "vectors", "logos", "texture", "textures", "font", "fonts", "3d",
    "mockups desing", "mockups design", "templates", "template",
]

# Folders that hold a list of customers
CUSTOMER_CONTAINER_RE = re.compile(r"^(customers?|clients?)$", re.I)

# Grouping folders: not a project themselves, look inside them
MONTHS = (
    "jan|january|feb|february|mar|march|apr|april|may|jun|june|jul|july|aug|august|auguest"
    "|sep|sept|september|oct|october|nov|november|dec|december"
)
GROUPING_RES = [
    re.compile(r"^\d{4}$"),                                   # 2025
    re.compile(rf"^(\d{{1,2}}[-_ .]?)?({MONTHS})([-_ .]?\d{{2,4}})?$", re.I),  # June, 06-June, June 2024
    re.compile(r"^\d{1,2}[-_.]\d{1,2}[-_.]\d{2,4}$"),         # 21-06-2024
    re.compile(r"^\d{4}[-_.]\d{1,2}([-_.]\d{1,2})?$"),        # 2024-06-21
    re.compile(r"^designing\s*\d{4}$", re.I),                 # Designing 2024
    re.compile(r"^(orders?|oders?|mockups?|revisions?)$", re.I),  # e.g. an "Order" folder inside a customer
]

# Never scanned or moved
SKIP_DIR_NAMES = {"system volume information", "$recycle.bin", "found.000", "recycler"}
JUNK_FILES = {"thumbs.db", "desktop.ini", ".ds_store"}

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

UNKNOWN_CUSTOMER = "Unknown Customer"
OTHER_FOLDER = "Other"


def norm(s: str) -> str:
    """'Big-Kid ' -> 'bigkid' (only used for comparing names)."""
    return re.sub(r"[^a-z0-9&]", "", s.lower())


@dataclass
class Rules:
    customers: dict[str, list[str]] = field(default_factory=lambda: dict(DEFAULT_CUSTOMERS))
    other_categories: list[str] = field(default_factory=lambda: list(DEFAULT_OTHER_CATEGORIES))

    def __post_init__(self) -> None:
        self._alias: dict[str, str] = {}
        for canon, aliases in self.customers.items():
            self._alias[norm(canon)] = canon
            for a in aliases:
                self._alias[norm(a)] = canon
        self._other = {norm(c) for c in self.other_categories}

    # ---- detection ----
    def is_grouping(self, name: str) -> bool:
        n = name.strip()
        return any(r.match(n) for r in GROUPING_RES)

    def is_customer_container(self, name: str) -> bool:
        return bool(CUSTOMER_CONTAINER_RE.match(name.strip()))

    def is_other(self, name: str) -> bool:
        return norm(name) in self._other

    def known_customer(self, name: str) -> str | None:
        """Folder name is exactly a known customer (any spelling)."""
        return self._alias.get(norm(name))

    def customer_in_text(self, text: str) -> str | None:
        """Find a customer inside a project name, e.g. 'Bashers mock (Big Kid Sunga)'.

        Check text in brackets first, then the whole name (longest alias first).
        """
        for inside in re.findall(r"\(([^)]*)\)", text):
            c = self._alias.get(norm(inside))
            if c:
                return c
            for alias in sorted(self._alias, key=len, reverse=True):
                if len(alias) >= 4 and alias in norm(inside):
                    return self._alias[alias]
        whole = norm(text)
        for alias in sorted(self._alias, key=len, reverse=True):
            if len(alias) >= 5 and alias in whole:
                return self._alias[alias]
        return None

    def canonical_customer(self, folder_name: str) -> str:
        """Customer folder name -> one clean name, so spelling variants merge."""
        return self.known_customer(folder_name) or " ".join(folder_name.split()).title()


def load_rules(settings_file: Path | None) -> Rules:
    if settings_file and settings_file.exists():
        data = json.loads(settings_file.read_text(encoding="utf-8"))
        return Rules(
            customers=data.get("customers", DEFAULT_CUSTOMERS),
            other_categories=data.get("other_categories", DEFAULT_OTHER_CATEGORIES),
        )
    return Rules()


def write_default_settings(settings_file: Path) -> None:
    if settings_file.exists():
        return
    settings_file.write_text(
        json.dumps(
            {"customers": DEFAULT_CUSTOMERS, "other_categories": DEFAULT_OTHER_CATEGORIES},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
