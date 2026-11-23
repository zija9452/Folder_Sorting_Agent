# Folder Sorter: Project Documentation

## 1. What is this?

Folder Sorter is a Windows app that organizes design work on a hard disk by **date and customer**.

The company's data is spread over hard disks in many different layouts (designer → customer → project, or
designer → month → date → project). This tool scans a disk and moves every project into one clean layout:

```
<Drive>\Sorted\
   2024\
      Big Kid\
         06-June\
            BASHERS mock #1 (Big Kid Sunga)\   <- whole project folder (.ai, fonts, jpg, ...)
      Velocity Sports\
         03-March\
      Unknown Customer\
         08-August\
      Other\
         Practice\
         Fonts\
         Loose Files\
```

| Type of work | Goes to |
|---|---|
| Customer project | `Year\Customer\MM-Month\<project folder>` |
| Not customer work (Practice, Fonts, Texture, Patterns, 3D, ...) | `Year\Other\<category>\` (no month) |
| Project with no customer found | `Year\Unknown Customer\MM-Month\<project folder>` |

## 2. Main rules

- **A project folder is never split.** The `.ai` file, its fonts, its JPG mockups and order files stay together.
- **Date = last modified date.** A project's date is the newest "modified" date of the files inside it.
  The "created" date is not used, because copying files resets it. The date stored inside `.ai` files is
  not used either, because "Save As" from an old file carries the old date.
- **Duplicates are kept.** Nothing is merged or removed.
- **Same name in the same place** gets a number: `Project`, `Project (1)`, `Project (2)`.
- **Nothing is deleted.** Folders are only moved. The only exception is the optional "Done" step (see below),
  which removes folders that are already empty.
- **Everything can be undone.** Every move is written to a log first.

## 3. How to use it

1. Connect the hard disk.
2. Double-click **`Folder Sorter.exe`** (or its desktop shortcut). A browser page opens.
   - There is no black window. The app shows an icon next to the clock (it may be under the `^` arrow).
   - Right-click the icon: **Open Folder Sorter**, **Start with Windows** (off by default), **Quit**.
   - Double-clicking the `.exe` again while it runs only opens the browser again.
   - Quit when you are done. The app does not run all the time.
3. **Step 1: Choose the drive.** Click a drive, or use "Choose a folder inside…" to sort only one folder.
4. **Step 2: Scan.** This only reads the disk. It creates an **Excel plan**.
5. **Review the Excel plan** (button "Open Excel plan"):
   - Each row is one project folder or one "Other" item.
   - **Yellow rows** have no customer. Type the customer name, or leave them as "Unknown Customer".
   - Set `Move?` to `No` for anything that should stay where it is.
   - Customer, Year, Month and Type can all be changed.
   - **Save and close Excel.**
6. **Step 3: Sort.** Moves everything as written in the Excel plan. On the same drive this is instant
   and needs no extra space.
7. **Step 4: Check and finish.** Open the sorted folder and check it, then choose one:
   - **Done – remove empty old folders:** removes old folders that are now empty. A folder that still holds
     any file is kept. Undo still works after this.
   - **Undo last sort:** moves everything back to where it was.

## 4. How it recognizes folders

| Folder looks like | Treated as | Example |
|---|---|---|
| `Customer`, `Customers`, `Clients` | List of customers | `Sarim 2024\Customers\` |
| Known customer name (any spelling) | Customer | `BIG KID`, `Big kid`, `Velocity Sprots` |
| Year, month, date, `Order`, `Designing 2024` | Grouping only (look inside) | `2025`, `June`, `21-06-2024`, `Order` |
| Practice, Test, Fonts, Texture, Patterns, Vector, Logos, 3D, UI Design | Other | `Abdullah 2024\Practice\` |
| Designer folder | Container (look inside) | `Old Designers`, `Sarim 2024` |
| Anything else | One project | `BOMBERS FALL - NEW MOCK` |

When a project is not inside a customer folder, the customer is looked for in:

1. **The project name**, e.g. `Bashers mock #1 (Big Kid Sunga)` → Big Kid.
2. **The same project name elsewhere**, e.g. `Sabotage mock#4` matches `Sabotage mock #2` under Big Kid.
   The Excel row then says "please check".

If nothing matches, the project goes to **Unknown Customer** and its Excel row is yellow.

Spelling variants are merged into one name (`BIG KID` / `Big kid` / `Big Kid Sunga` → `Big Kid`).
New customers and categories can be added in **`settings.json`** next to the `.exe`, without changing code.

## 5. Results on the "My Book" drive (F:)

A read-only test scan (nothing moved) found:

| | |
|---|---|
| Files | 31,581 (Thumbs.db not counted) |
| Items to move | 2,104 |
| Scan time | about 45 seconds |
| Customer not found | 449 (mostly in `Kabir 2024 -2025\Designing 2024`, where folders have no customer name) |

## 6. Safety

- Runs only on this computer (`127.0.0.1`). Nobody can reach it from the network or the internet.
- No data leaves the computer. No AI service or cloud is used.
- Scan only reads. Sort only moves. Undo moves everything back.
- The move log is written after every single move, so Undo works even if the app or the PC stops halfway.
- Windows system folders (`System Volume Information`, `$RECYCLE.BIN`) and files in the drive root
  (installers etc.) are never touched.
- Paths longer than 260 characters are supported.

Files kept by the app (inside the output folder):

| File | Purpose |
|---|---|
| `Sorted\_sorting\sorting_plan.xlsx` | The plan. Each row shows its result in the Status column after sorting |
| `Sorted\_sorting\move_log.csv` | Every move (from → to). Used by Undo |
| `Sorted\_sorting\scan_info.json` | Which folder was scanned. Used by "Done" |

## 7. Why a local app and not the cloud?

The program that moves folders must run on the PC where the hard disk is connected.
A cloud server cannot see or change a disk inside the office PC, and a browser page cannot move
whole folders. So the app runs locally and only uses the browser to show its screen.

## 8. Technical overview

| Part | Technology | Location |
|---|---|---|
| Scanner, Excel plan, mover, API | Python 3.12, uv, FastAPI, openpyxl | `backend/src/sorter/` |
| User interface | Next.js 16 (static export), Tailwind CSS | `frontend/` |
| Windows app | PyInstaller (one `.exe`, includes Python and the UI), pystray tray icon | `dist/Folder Sorter.exe` |

Backend files:

| File | Does |
|---|---|
| `server.py` | Starts the local web server, serves the UI and the API, opens the browser |
| `scanner.py` | Reads the disk and decides what each folder is (customer / project / other) |
| `plan.py` | Writes and reads the Excel plan, builds the target path |
| `mover.py` | Sort, Undo and "Done" (remove empty folders) |
| `config.py` | Default customer names, spellings and "Other" categories |
| `tray.py` | `.exe` mode: tray icon, single copy, "Start with Windows" |

### Commands

```bash
# run tests
cd backend
uv run pytest

# run the app from source (UI + API on http://127.0.0.1:47821)
uv run folder-sorter

# work on the UI with live reload (needs the command above running too)
cd frontend
npm run dev                      # http://localhost:3000

# build a new Folder Sorter.exe (builds the UI first)
cd backend
uv run python packaging/build.py # result: dist/Folder Sorter.exe
```

If port 47821 is already in use, the app picks the next free port and prints it.

## 9. Known limits

- A customer can only be found if it appears in a folder name or project name. Projects in folders like
  `Designing 2024\June\21-06-2024\` often need the customer typed in Excel.
- The `.exe` is not code-signed, so Windows may show "Windows protected your PC" the first time.
  Click **More info → Run anyway**. A code-signing certificate removes this message.
- Moving to a **different** drive copies the data and then removes the original, which is slow and needs
  free space. Keep the `Sorted` folder on the same drive.
