# Folder Sorting Agent - Plan

## Goal
Company ki alag alag hard disks ka data scan karke date ke hisaab se sort karna:
`Year\Month\file`

## Final decisions
| Topic | Decision |
|---|---|
| Kya karna hai | Sirf sorting, aur kuch nahi |
| Duplicates | Jaise hain waise rahenge, unhe chheda nahi jayega |
| Same naam ki file | `logo.ai`, `logo (1).ai`, `logo (2).ai`, koi overwrite nahi hoga |
| File types | Zyada tar Adobe files (.ai) |
| Tool | Python script (AI agent ki zaroorat ka final faisla structure dekh kar hoga) |

## Date kaise li jayegi (priority order)
1. **.ai file ke andar ka metadata (XMP CreateDate)**: file banne ki asal date, copy karne se nahi badalti
2. **Modified date**: agar metadata na mile
3. Agar koi date na mile to file `Unknown-Date` folder mein jayegi

## Steps
1. **Scan**: saari disks ki har file ki list (naam, path, size, date) ek CSV/Excel mein. Koi file chhedi nahi jayegi.
2. **Report**: har saal/mahine mein kitni files hain.
3. **Dry run**: script sirf batayegi ki kaunsi file kahan jayegi. Aap check karke OK karenge.
4. **Sorting**: Year\Month folders banenge aur files unmein rakhi jayengi. Har action log mein likha jayega taake undo ho sake.
5. **Verify**: file count aur size match kiye jayenge.

## Output ka example
```
E:\Sorted\
   2023\
      01-January\
      02-February\
   2024\
      03-March\
         logo.ai
         logo (1).ai
```

## Safety
- Pehle chhote test folder par chalana
- Destination disk par khali jagah pehle check karna
- Log file se undo ki suvidha

## Scan findings: F:\ "My Book" (2026-11-23, sirf padha, kuch change nahi kiya)
- 33,969 files, 472 GB. Do main folders: `Old Designers` (A.Wasay, Abdullah 2024, Kabir 2024-2025) aur `Sarim 2024`
- Structure: **Designer > Customer > Project folder > files** (jaise `Sarim 2024\Customers\Velocity\BOMBERS FALL - NEW MOCK\`)
- Ek project folder mein .ai + .jpg/.png mockups + fonts (.ttf/.otf) saath hote hain
- Types: .jpg 21k, .png 3.3k, .ai 2.5k (252 GB), .tif 878 (166 GB), fonts 1.7k, Thumbs.db 2.4k (Windows ki kachra file)
- **Created date bekaar hai**: saari 2024-2026 hain, kyunki copy karte waqt badal gayi
- **.ai ki XMP CreateDate dhoka de sakti hai**: purani file se "Save As" karne par purani date aa jaati hai (jaise June 2024 ke project mein 2023 ki date)
- **Modified date sabse sahi lagti hai**: 1994-2026 ki range hai, zyada tar 2023-2025
- Folder 12 levels tak gehre hain

## Recommendation (scan ke baad)
- Date: **Modified date** use karna (XMP nahi)
- Har file ko alag sort karne se project toot jayega (.ai ek month mein, uske mockup/fonts doosre month mein). Behtar hai ki **poora project folder ek unit ki tarah** uski latest file ki date wale month mein jaye
- Thumbs.db ko ignore karna
- Non-tech user ke liye: double-click se chalne wala tool, jo pehle sirf scan karke Excel report de

## FINAL structure (user decision)
`Year\Month\Customer\Project folder\` (poora project folder ek unit ki tarah move hoga: .ai + fonts + jpg + details saath)
- Project ki date = us folder ki sabse latest Modified file ki date
- Same naam ka project folder pehle se ho to: `Project (1)`, `Project (2)`

## Customer kaise pehchana jayega (scan ke mutabiq)
- Kul ~1,250 project folders
- Zyada tar customer path mein hi hai: `Designer\Customer(s)\<CUSTOMER>\<Project>` ya `Kabir\2025\<CUSTOMER>\<Project>`
- Masla 1, spelling farq: `BIG KID / Big Kid / Big kid`, `VELOCITY SPORTS / Velocity / Velocity Sprots`, `FAT BOY / Fatboy / Fad boy`, `TORVVO / TROVVO`. Iske liye ek customer-name list (Excel) hogi jisme sab ek naam par map honge
- Masla 2, `Kabir\Designing 2024\<Month>\<Date>\<Project>`: yahan customer folder nahi hai. Kabhi kabhi naam mein hota hai, jaise `(Big Kid Sunga)` ya `(Moet City)`. Jo na mile wo `Unknown Customer` mein jayega
- Masla 3, Practice / Test / patterns / Vector / UI Design: inka koi customer nahi, ye `No Customer` (ya Practice) mein jayenge

## Tool ka flow (non-tech user ke liye)
1. **Scan** → Excel banegi: har project ki ek line (purana path, date, customer ka andaza, naya path). Kuch move nahi hoga
2. User Excel dekhega aur galat ya khali customer theek karega
3. **Sort** → Excel ke mutabiq folders move honge. Same drive par move foran hota hai aur extra jagah nahi leta. Har move log mein likha jayega
4. **Undo** → log se sab wapas purani jagah

## Aur decisions
- Month ka format: `06-June`
- Destination: usi disk par, `F:\Sorted\`
- User ne kaha "sirf customer order ka data sort karna hai"

## Order / Mockup ka scan (5,951 folders)
- "Order" naam wale 272, "Mock" wale 1,522, "Revision" wale 600
- **Order aksar mockup folder ke ANDAR hota hai**, jaise `Berkland mock asap\...\BERKLEY ... JERSEY ORDER #5708` ya `SYNERGY SUMMER MOCKUP\Oder\...`
- Aur ulta bhi hota hai: `Bearbies Order\` ke andar `Bearbies Mockup\` aur `Test Print\`
- Matlab ek customer ka kaam (mockup, phir revision, phir order) ek hi project folder mein hai, use alag nahi karna chahiye
- Non-customer cheezein: Practice, Practice2, Test, UI Design, patterns, Vector, Logos, Texture, Patten, 3D, Mockups Desing, Font

## Abhi decide hona baaki hai (folder structure dekhne ke baad)
- [ ] Abhi data kaisa pada hai (current structure)
- [ ] Sort hone ke baad exact structure (month ka naam `03-March`, `03`, ya `March`?)
- [ ] Har file alag sort karni hai ya poore folder as-it-is
- [ ] Copy ya Move (recommended: Copy)
- [ ] Sorted data kahan jayega (nayi disk ya usi disk par)
- [ ] Data kitna hai (GB/TB, kitni disks)
- [ ] Script kaafi hai ya agent chahiye

## Build status (2026-11-23)
- Tool bana diya: `backend/` (Python + uv + FastAPI) aur `frontend/` (Next.js 16.4, static export)
- Chalane ka tareeqa: `Start Folder Sorter.bat` par double-click karein, browser mein UI khul jayegi
- Flow: Drive chunein → Scan (Excel plan banta hai) → Excel mein peeli lines theek karein → Sort → zaroorat ho to Undo
- F: ka dry scan (sirf padha gaya, kuch move nahi hua): 2,104 items, 31,581 files, 45 second. 449 projects ka customer nahi mila (zyada tar `Kabir\Designing 2024`)
- Customer na mile to: `Year\Month\Unknown Customer\<project>`, aur Excel mein wo line peeli hoti hai
- Tests: `cd backend && uv run pytest` (nakli drive par scan → sort → undo, aur Excel edits)
- Abhi baaki: asli F: par pehla Sort user khud karega, Excel check karne ke baad
