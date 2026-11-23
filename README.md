# Folder Sorter

Sorts design work on a hard disk into this layout:

```
<Drive>\Sorted\
   2024\
      06-June\
         Velocity Sports\
            BOMBERS FALL - NEW MOCK\     <- the whole project folder (.ai, fonts, jpg...)
         Unknown Customer\
            PINE O MINE - NEW MOCK\
      Other\
         Practice\
         Fonts\
         Loose Files\
```

- **Customer work** goes to `Year\MM-Month\Customer\<project folder>`.
- **Other work** (Practice, Fonts, Texture, Patterns, 3D...) goes to `Year\Other\<category>\`. No month.
- A project folder is always moved **as a whole**. Its date is the newest "modified" date of the files inside.
- Same name in the same place gets `(1)`, `(2)`... Duplicates are kept. **Nothing is ever deleted.**

## For the person using it

1. Connect the hard disk.
2. Double-click **`Folder Sorter.exe`** (or its desktop shortcut). A browser page opens.
   The app runs in the background with an icon next to the clock. Right-click it -> **Quit** when done.
   Nothing needs to be installed.
3. **Step 1:** click the drive.
4. **Step 2:** press **Start scan**. This only reads the disk and makes an Excel plan.
5. Press **Open Excel plan**. Yellow rows have no customer: type the customer name, or leave them.
   Set `Move?` to `No` for anything that should stay where it is. **Save and close Excel.**
6. **Step 3:** press **Sort**.
7. **Step 4:** press **Open sorted folder** and check it. Then press **Done – remove empty old folders**
   (removes only folders that are now empty), or **Undo last sort** to put everything back.

The plan and a log of every move are kept in `<Drive>\Sorted\_sorting\`.

The first start needs internet once (it downloads Python and the packages). After that it works offline.

## Teaching it new customers / categories

Optional: create a file `settings.json` next to `Folder Sorter.exe` (the app does not create it).
Add customer spellings or new "Other" categories there, then scan again:

```json
{
  "customers": { "Big Kid": ["big kid", "bigkid", "big kid sunga"] },
  "other_categories": ["practice", "fonts", "texture"]
}
```

## Building the .exe

```bash
cd backend
uv run python packaging/build.py     # builds the UI, then dist/Folder Sorter.exe
```

Copy `dist/Folder Sorter.exe` to any Windows PC. Windows may show "Windows protected your PC"
the first time (the file is not signed): click **More info -> Run anyway**.

## For developers

| Part | Tech | Folder |
|---|---|---|
| Scanner, Excel plan, mover, API | Python 3.12 + uv, FastAPI, openpyxl | `backend/` |
| UI | Next.js 16 (static export) + Tailwind | `frontend/` |

```bash
# backend
cd backend
uv run pytest                      # tests
uv run python -m sorter.server     # API + built UI on http://127.0.0.1:47821

# frontend (dev mode talks to the API on port 47821)
cd frontend
npm install
npm run dev                        # http://localhost:3000
npm run build                      # writes frontend/out, which the Python server serves
```

To hand it over: copy the whole folder **without** `backend/.venv`, `frontend/node_modules`
and `frontend/.next`. The built UI (`frontend/out`) must be included.
