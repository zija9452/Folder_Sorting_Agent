# Folder Sorter

A small Windows app I built to clean up years of design work spread across our company's hard disks and file server.

![Folder Sorter](docs/screenshot.png)

## The problem

We are a sportswear design team. Every designer kept files their own way: some by customer, some by month,
some by day (`Designing 2024\June\21-06-2024\...`), some just in a "Customer" folder with everything inside.
One 12 TB disk alone had **34,000 files and 470 GB** of `.ai` files, mockups, fonts and order sheets.
Finding "everything we did for Big Kid in June 2024" meant opening ten folders on three drives.

I wanted one layout for everything:

```
Sorted\
  2024\
    Big Kid\
      06-June\
        BASHERS mock #1\        <- the whole project: .ai, fonts, jpg mockups, order sheet
    Velocity Sports\
      03-March\
    Other\
      Practice\
      Fonts (02-08-2024)\
```

Customer work goes to **Year → Customer → Month**. Everything that isn't customer work (practice files,
fonts, textures, patterns) goes to **Year → Other**.

## What it does

- **Keeps projects together.** A project folder is moved as one piece, so an `.ai` file never gets separated
  from its fonts and mockups.
- **Works out the customer by itself.** It reads `Customer` folders, merges different spellings
  (`BIG KID`, `Big kid`, `Big Kid Sunga` → `Big Kid`), looks for the customer in the project name
  (`Bashers mock #1 (Big Kid Sunga)`), and matches projects with the same name in other designers' folders.
- **Uses the right date.** The "created" date is useless after files are copied, and the date inside `.ai` files
  survives "Save As" from old templates. So a project is dated by the newest *modified* file inside it.
  Old fonts (some from 1998) don't pull a project back in time: if a folder is named like `02-08-2024`, that date wins.
- **Asks before it moves anything.** The scan only reads and produces an Excel plan. Rows without a customer are
  highlighted, and anyone can fix a customer, year or month in Excel before sorting.
- **Can always be undone.** Every move is logged as it happens. Undo puts everything back, even after a crash
  halfway through.
- **Never deletes.** Duplicates stay. Same names get `(1)`, `(2)`. The optional "Finish" step only removes
  folders that are already empty.
- **Works on local disks, USB drives and network shares** (`\\srv-1\D`). Moving within one drive is a rename,
  so 470 GB "moves" in seconds without needing free space.
- **Ignores junk.** `Thumbs.db`, Office lock files, and hidden system folders (including the ones a USB virus
  created on one of our drives) are skipped.

## Using it

1. Double-click `Folder Sorter.exe`. A page opens in the browser, and a small icon sits next to the clock.
2. Pick a drive, a folder, or type a network path like `\\srv-1`.
3. **Scan**, then open the Excel plan and check the yellow rows.
4. **Sort**.
5. Look at the result, then **Finish** (remove empty old folders) or **Undo**.

Nothing to install. The `.exe` contains Python, the server and the UI. It only listens on `127.0.0.1`,
so nobody else on the network can reach it, and no data leaves the computer.

## Results

First real run, on one external disk:

| | |
|---|---|
| Files scanned | 31,581 |
| Projects and items found | 2,098 |
| Scan time | ~45 seconds |
| Customer found automatically | 79% |
| Customer typed in Excel by a person | the rest (mostly one designer's day-by-day folders with no customer names) |

## How it's built

| Part | Tech |
|---|---|
| Scanner, rules, Excel plan, mover, undo | Python 3.12, FastAPI, openpyxl |
| UI | Next.js 16 (static export), Tailwind CSS |
| Windows app | PyInstaller single `.exe`, tray icon with pystray |
| Package management | uv (Python), npm (UI) |

```
backend/src/sorter/
  scanner.py   reads the disk, decides what every folder is
  config.py    customer spellings and "Other" categories
  plan.py      writes and reads the Excel plan
  mover.py     sort, undo, finish
  server.py    local API + serves the UI
  tray.py      .exe mode: tray icon, single instance, start with Windows
frontend/      the UI
```

A few decisions worth mentioning:

- **No AI.** I considered sending folder names to an LLM to guess missing customers. The names that have no
  customer (`PINE O MINE - NEW MOCK`) don't contain the answer, so a model would only guess, and a wrong guess
  is harder to spot than an empty cell. A rule-based scanner plus a human pass in Excel was more reliable, free,
  and keeps company data on the machine.
- **Not a website.** A browser or cloud server can't move folders on a disk in the office. The UI is a web page,
  but the program that touches files runs locally.
- **Excel as the review step.** Everyone in the office already knows Excel. It was the simplest way to let a
  non-technical person correct the machine before anything moves.

## Development

```bash
cd backend
uv run pytest                      # tests: scan, sort, undo, finish, Excel edits, edge cases
uv run folder-sorter               # run from source on http://127.0.0.1:47821

cd frontend
npm run dev                        # UI with live reload (talks to the server above)

cd backend
uv run python packaging/build.py   # builds the UI, then dist/Folder Sorter.exe
```

New customer spellings or "Other" categories can be added without code, in an optional `settings.json`
next to the `.exe`:

```json
{
  "customers": { "Big Kid": ["big kid", "bigkid", "big kid sunga"] },
  "other_categories": ["practice", "fonts", "texture"]
}
```

More detail on the rules and safety checks is in [DOCUMENTATION.md](DOCUMENTATION.md).
