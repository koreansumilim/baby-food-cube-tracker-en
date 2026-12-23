# CubeShelf — Baby Food Cube & Freezer Inventory Tracker (`baby-food-cube-tracker-en`)

`https://koreansumilim.github.io/baby-food-cube-tracker-en/`

The English edition of **한입큐브**, a free web tool that keeps baby food cubes and freezer portions **labeled and in order at a glance**. Zero-cost static site; no login, no install. Every record lives only in this browser's `localStorage` (`cubeshelf.v1.state`) — zero external requests. Deployed 2026-12-24.

> ⚠️ Storage tips follow general CDC/AAP infant food guidance (refrigerate homemade baby food 1–2 days, freeze 1–2 months, never refreeze thawed food, discard leftovers after a feeding). **This tool is for organization only and does not replace pediatric medical advice.** If you suspect an allergic reaction, contact your pediatrician right away.

## Files

| File | Description |
| --- | --- |
| `index.html` | Always-visible safety/disclaimer note, 4 bottom tabs (Freezer / Log / Allergy / Share), add-food · detail · day-record · summary sheets, 8-question FAQ (JSON-LD `WebApplication` + `FAQPage` matching the visible text exactly) |
| `styles.css` | Sage · lavender · cream · peach pastel shelf theme (visually distinct from the Korean edition). Big one-hand buttons (−1 Take 56px, intake 54px, Add food 58px, bottom tabs 58px), responsive 320px → desktop, print styles |
| `app.js` | Stock, FIFO order, D-day, taken-vs-eaten separation, 3-second Undo, 3-day allergy trial, summary/CSV, share/backup logic |
| `config.js` | `siteUrl`, storage limit options, overseas affiliate slot (`affiliate.enabled:false`), printable labels & menu sheet slot (`guide.enabled:false`) |
| `manifest.webmanifest` · `icons/` | Add-to-home-screen manifest and 192/512/apple-touch/favicon icons |
| `previews/` | OG image (1200×630) and verification screenshots |
| `robots.txt` / `sitemap.xml` | Crawling + sitemap (lastmod 2026-12-24) |
| `tests/verify.py` | Local Playwright end-to-end check (`python3 tests/verify.py` → `tests/report.json`) |

## Six core features

1. **Taken vs. eaten** — Tap `−1 Take`: stock drops by one and a pending row appears under "Taken today". Then choose how much baby actually ate (Ate all / Half / A little / Refused). Intake is stored separately from stock, so a refused cube does not go back into the freezer, and you can edit intake later in the Log tab.
2. **Undo & restore** — Taking, finishing, deleting, deleting a trial, Clear everything, and Reset to sample data all show a **3-second Undo toast**. The last cube of a food moves to **Finished & removed** as "Finished"; deleted foods appear there as "Deleted". Each row has a **↩ Restore** button.
3. **D-day traffic light + storage limit** — `D-2 or less red / D-3–4 amber / D-5 or more plenty green`. Switch between **7-day guideline** and **14-day home** at the top of the Freezer tab; every cube's D-day recalculates instantly (choice is saved). Cubes sort oldest-frozen-first (**FIFO**). Fresh (non-cube) foods use their own limit (1, 2, 3, 5, or 7 days).
4. **Category colors + fresh foods** — Grains (butter), Protein (peach), Veggies (sage), Fruit (rose), Snacks (lavender), with category filters. "＋ Add food" lets you add a **Cube (frozen)** or **Fresh (not a cube)** such as mashed banana.
5. **3-day allergy trial + pediatrician summary/CSV** — Start a food with its Day 1 date, then record Day 1/2/3: intake, reaction (No reaction / Rash / Redness around mouth / Diarrhea / Vomiting / Other), preference, and notes. Reorder with ▲▼. Includes a print-friendly **Pediatrician summary** and **CSV download** (UTF-8 BOM, Excel-ready). The summary also lists the baby's name (optional) and foods offered in the last 14 days.
6. **Backup & family share** — In Share & Backup, one-tap copy of **Today's menu** and **This week's shopping list** (low stock · foods to introduce · manual notes). **JSON backup download / restore file**, Reset to sample data, Clear everything (with Undo).

## Monetization slots (`config.js`)

- **Overseas affiliate slot** — `affiliate.enabled: false`, `url: ''` by default. While off it shows only neutral freezer-prep tips ("Prep check"), no link and no disclosure. Put an approved link in `url` and set `enabled: true` to add a "Shop freezer essentials" link (`target="_blank" rel="sponsored noopener"`) plus an 11px disclosure line.
- **Printable labels & weekly menu sheet PDF slot** — `guide.enabled: false`, `showPlaceholder: true` by default: a non-clickable "coming soon" note. Connect it with `url` + `enabled: true` when a PDF exists.

## Verification

```bash
cd projects/baby-food-cube-tracker-en
python3 tests/verify.py        # local ThreadingHTTPServer + Playwright, writes tests/report.json
```

- 2026-12-24 local check **126/126 passed**: all six feature flows (take · undo · finish restore · delete restore · fresh food · filters · reload persistence · 3-day trial · reorder · summary · CSV · copy · backup/restore/clear/seed · slots default/mock enabled), SEO/JSON-LD FAQ match, console errors 0 · page exceptions 0 · external requests 0, mobile 390px and 320px horizontal scroll 0, desktop 1280px horizontal scroll 0, touch target sizes.
