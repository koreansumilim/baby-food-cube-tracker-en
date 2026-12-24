# CubeShelf — Baby Food Cube & Freezer Inventory Tracker (`baby-food-cube-tracker-en`)

`https://koreansumilim.github.io/baby-food-cube-tracker-en/`

The English edition of **한입큐브** (US / UK localization update, 2026-12-24 v2), a free web tool that keeps baby food cubes and freezer portions **labeled and in order at a glance**. Zero-cost static site; no login, no install. Every record lives only in this browser's `localStorage` (`cubeshelf.v1.state`) — zero external requests.

> ⚠️ Storage tips follow **FoodSafety.gov** and CDC/AAP infant food guidance (homemade baby foods: 1–2 days in the fridge · 1–2 months in the freezer; never refreeze thawed food; discard leftovers after a feeding). **This tool is for organization only and does not replace pediatric medical advice.** If you suspect an allergic reaction, contact your pediatrician right away.

## Files

| File | Description |
| --- | --- |
| `index.html` | Always-visible FoodSafety.gov + disclaimer note, sticky/bottom tab bar (Freezer / Log / Allergy / Share), add-food · detail · day-record · summary sheets, 11-question FAQ (JSON-LD `WebApplication` + `FAQPage` matching the visible text exactly), printable label sheet container |
| `styles.css` | Sage · lavender · cream · peach pastel shelf theme. Mobile (<700px): fixed bottom tab bar. Desktop (≥700px): tab bar is sticky at the top so it never covers the first cube card. Print styles for the pediatrician summary and freezer labels |
| `app.js` | Stock, FIFO, D-day, storage-limit thresholds, units, texture tags, FDA Top 9 allergens, taken-vs-eaten logging, 3-second Undo, 3-day allergy trial, summary/CSV, share/backup, printable labels |
| `config.js` | `siteUrl`, `shelfLife` (FoodSafety.gov options + thresholds + source URL), `units` (oz/tbsp/g grams), `allergens` (FDA Top 9), `textures` (Purée / Mashed / Finger food (BLW)), affiliate slot (`enabled:false`), printable PDF slot (`enabled:false`) |
| `manifest.webmanifest` · `icons/` | Add-to-home-screen manifest and 192/512/apple-touch/favicon icons |
| `a2hs.js` | Shared "Add to Home Screen" button module (dependency-free, zero external requests, identical to `projects/shared/a2hs.js`) — one small button in the footer |
| `previews/` | OG image (1200×630) and verification screenshots |
| `robots.txt` / `sitemap.xml` | Crawling + sitemap (lastmod 2026-12-24) |
| `tests/verify.py` | Local Playwright end-to-end check (`python3 tests/verify.py` → `tests/report.json`) |

## What's new in v2 (US / UK localization, 2026-12-24)

1. **FoodSafety.gov storage limit selector** — `30 days (1 mo · Best quality)` (default) / `60 days (2 mo · FoodSafety.gov)` / `14 days (Short)`. The D-day traffic light scales with the limit: 30d → D-5 red / D-10 amber; 60d → D-7 red / D-14 amber; 14d → D-2 red / D-4 amber (fresh non-cube foods keep 1–7 day limits with D-2 / D-4). The legend, the "Due in N days" stat label, and the "Use by" date recalculate instantly. Source link: <https://www.foodsafety.gov/people-at-risk/children-under-five> (*Homemade baby foods: 1–2 days fridge · 1–2 months freezer*).
   - **Legacy `localStorage` migration**: v1 values `home14` → `d14` (14-day short), `std7` → `mo1` (new 30-day default), unknown → default. Old items without `grams`/`texture` load with 30 g (1 oz) and no texture badge; missing `allergens` are initialised.
2. **Cube size units — oz (default, 1 oz ≈ 30 g) · tbsp (1 tbsp ≈ 15 g) · g** — toggle in the storage-limit box. Cube size is entered in the add-food sheet; amount per cube, amount left, the total-weight stat (`≈ 11 oz`), detail sheet, and printable labels all use the chosen unit. Each item stores `grams` (canonical) so switching units never changes the food.
3. **FDA Top 9 allergen tracker (Allergy tab)** — Milk · Egg · Peanut · Tree nuts · Soy · Wheat · Fish · Shellfish · Sesame. Each row has one-tap status (`Not tried` / `Testing` / `Safe so far` / `Watch`) and an introduction date (auto-filled to today when a status is picked; the summary shows `N of 9 introduced · safe · testing · watch`). Included in the Pediatrician summary and JSON backup. The existing 3-day allergy trial is unchanged and sits below it.
4. **Texture / stage tags** — `Purée` · `Mashed` · `Finger food (BLW)` (optional, picked in the add-food sheet) shown as pastel badges on cards and filterable with the `All textures` chip row.
5. **Under-12-months safety check** — collapsible card in the Allergy tab: No honey under 12 months · No whole nuts / choking hazards · No added salt or sugar · Thaw/reheat, stir, test lukewarm (FoodSafety.gov + CDC links, disclaimer kept).
6. **Print labels** — `🏷️ Print labels` button in the Freezer toolbar builds a printable sheet with one label per cube (or fresh portion) currently in the freezer: food name · `Frozen` date · `Use by` date · amount per cube · texture · `1/4` count, in a 2-column grid with dotted cut lines (`@media print` + `body.label-print`).

Also kept from v1: taken-vs-eaten logging, 3-second Undo toast & restore list, FIFO sorting, category colors, fresh (non-cube) foods, 3-day allergy trial + Pediatrician summary + CSV, JSON backup/restore, one-tap copy of today's menu & shopping list, and the `config.js` slots (all OFF by default, tips only).

## v1 core features (still in place)

1. **Taken vs. eaten** — Tap `−1 Take`: stock drops by one and a pending row appears under "Taken today", then choose Ate all / Half / A little / Refused. Intake is stored separately from stock; editable later in the Log tab.
2. **Undo & restore** — 3-second Undo toast on take / finish / delete / trial delete / clear / reseed; `Finished & removed` list with `↩ Restore`.
3. **D-day traffic light + FIFO** — oldest-frozen first; thresholds follow the selected FoodSafety.gov limit.
4. **Category colors + fresh foods** — Grains · Protein · Veggies · Fruit · Snacks; `Cube (frozen)` or `Fresh (not a cube)` (1/2/3/5/7-day limit).
5. **3-day allergy trial + pediatrician summary/CSV** — Day 1–3 intake, reaction, preference, notes; reorder with ▲▼; print-friendly summary (now also lists the FDA Top 9 allergens) + UTF-8 BOM CSV.
6. **Backup & family share** — one-tap copy of Today's menu and This week's shopping list; JSON backup download / restore; Reset to sample data; Clear everything.

## Monetization slots (`config.js`)

- **Overseas affiliate slot** — `affiliate.enabled: false`, `url: ''` by default (tips only, no link/disclosure). Set `enabled: true` + `url` to add the sponsored link.
- **Printable labels PDF slot** — `guide.enabled: false`, `showPlaceholder: true`: a non-clickable note pointing to the in-app **Print labels** button until a PDF exists.

## Add to Home Screen button (`a2hs.js`)

A single small **`Add to Home Screen`** button sits at the top of the footer (no permanent description under it). It is the shared `projects/shared/a2hs.js` module, copied in as-is.

- Auto-hidden when already opened as a home-screen app (`display-mode: standalone` / `navigator.standalone === true`) or right after install.
- Android / desktop Chrome & Edge: `beforeinstallprompt` is captured and `prompt()` runs on tap.
- iPhone / iPad: a 2-line sheet on tap only — `Tap Share (□↑), then choose / 'Add to Home Screen'.` (close button, backdrop click, ESC).
- Any other browser: `Open the browser menu, then choose / 'Add to Home Screen'.` guidance sheet.

## Verification

```bash
cd projects/baby-food-cube-tracker-en
python3 tests/verify.py        # local ThreadingHTTPServer + Playwright, writes tests/report.json
python3 tests/verify_a2hs.py   # Add to Home Screen button checks, writes tests/report_a2hs.json
```

- 2026-12-24 v2 local check **161/161 passed**: all six v1 flows + FoodSafety.gov limit switch (30/60/14d) & threshold scaling, legacy `std7`/`home14` migration, oz/tbsp/g units, texture pick/filter, FDA Top 9 allergen tracker (tap status, date, reset), under-12 safety card, Print labels (15 labels built, per-cube counts, window.print once), summary allergens, desktop tab bar no-overlap (sticky top), FAQ 11 questions == JSON-LD, console errors 0 · page exceptions 0 · external requests 0, mobile 390px & 320px horizontal scroll 0, desktop 1280px horizontal scroll 0, touch target sizes.
- 2026-12-24 A2HS local check **46/46 passed** (single button, no permanent description, 390px horizontal scroll 0, iPhone 2-line sheet open/close ×3, standalone hidden ×2, beforeinstallprompt prompt(), console errors 0, external requests 0).
