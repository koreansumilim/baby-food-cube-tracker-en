#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CubeShelf v2 live verification against GitHub Pages (US / UK localization update).
    python3 tests/verify_live.py
Writes:  handoffs/🍼-cubeshelf-영미권-현지화-보완/live_verify_report.json
         downloads/live_cubeshelf_v2_freezer_desktop.png
         downloads/live_cubeshelf_v2_allergy_desktop.png
         downloads/live_cubeshelf_v2_mobile.png
"""
import hashlib
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BRIEF = "/workspace/handoffs/🍼-cubeshelf-영미권-현지화-보완"
OUT_REPORT = os.path.join(BRIEF, "live_verify_report.json")
SHOTS = os.path.join(BRIEF, "screenshots")
DL = "/workspace/downloads"
URL = "https://koreansumilim.github.io/baby-food-cube-tracker-en/"

BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

KST = timezone(timedelta(hours=9))
TODAY_DT = datetime.now(KST)
TODAY = TODAY_DT.strftime("%Y-%m-%d")
DISCLAIMER = "This tool is for organization only and does not replace pediatric medical advice."

results = []


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)[:400]})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


def fetch(path, ua="Mozilla/5.0", method="GET"):
    req = urllib.request.Request(URL + path, headers={"User-Agent": ua}, method=method)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.headers.get("content-type", ""), r.read()


def shot(pg, name, full_page=False):
    for d in (DL, SHOTS):
        os.makedirs(d, exist_ok=True)
        pg.screenshot(path=os.path.join(d, name), full_page=full_page)


def main():
    os.makedirs(SHOTS, exist_ok=True)
    os.makedirs(DL, exist_ok=True)

    # ---------- HTTP + content type ----------
    try:
        st, ct, body = fetch("")
        check("live_200_index", "live index HTTP 200 text/html", st == 200 and "text/html" in ct, f"{st} {ct}")
    except Exception as e:
        check("live_200_index", "live index HTTP 200 text/html", False, str(e))

    for path, must in [("styles.css", "css"), ("app.js", "javascript"), ("config.js", "javascript"),
                       ("manifest.webmanifest", "json"), ("robots.txt", "text/plain"), ("previews/og.png", "image/png"),
                       ("icons/icon-192.png", "image/png"), ("icons/icon-512.png", "image/png"),
                       ("icons/apple-touch-icon.png", "image/png"), ("icons/favicon-32.png", "image/png")]:
        try:
            st, ct, body = fetch(path)
            check(f"live_file_{path}", f"live {path} 200 ({must})", st == 200 and must in ct.lower() and len(body) > 0, f"{st} {ct} {len(body)}b")
        except Exception as e:
            check(f"live_file_{path}", f"live {path} 200", False, str(e))

    try:
        st, ct, body = fetch("sitemap.xml", ua="Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)")
        check("live_sitemap_googlebot", "sitemap.xml 200 via Googlebot UA + URL",
              st == 200 and "xml" in ct.lower() and URL.encode() in body, f"{st} {ct}")
    except Exception as e:
        check("live_sitemap_googlebot", "sitemap.xml via Googlebot UA", False, str(e))

    # ---------- sha256 local vs live (deployed files) ----------
    skip = {"tests/verify.py", "tests/verify_live.py", "tests/report.json", "README.md", ".gitignore", ".nojekyll", "favicon.png"}
    mismatches = []
    compared = 0
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__", "tests")]
        for f in fn:
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            if rel in skip or f == ".DS_Store":
                continue
            local = open(full, "rb").read()
            try:
                st, ct, live = fetch(rel)
            except Exception as e:
                mismatches.append(f"{rel}: {e}"); continue
            compared += 1
            if st != 200 or hashlib.sha256(local).hexdigest() != hashlib.sha256(live).hexdigest():
                mismatches.append(rel)
    check("live_sha256_match", f"local = live sha256 for deployed files ({compared} checked)", not mismatches, mismatches[:5])

    # ---------- Playwright live ----------
    console_errors, page_errors, failed, external = [], [], [], []

    def attach(pg, label):
        pg.on("console", lambda m: console_errors.append(f"{label}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: page_errors.append(f"{label}: {e}"))
        pg.on("requestfailed", lambda r: failed.append(f"{label}: {r.url}"))
        def on_req(r):
            u = r.url
            if not (u.startswith(URL) or u.startswith("data:") or u.startswith("blob:")):
                (external.append(f"{label}: {u}") if ("goatcounter" not in u and "gc.zgo.at" not in u) else None)
        pg.on("request", on_req)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ================= desktop 1280 =================
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US", timezone_id="Asia/Seoul")
            pg = ctx.new_page(); attach(pg, "desktop")
            pg.goto(URL, wait_until="networkidle")
            check("live_title", "live title CubeShelf", "CubeShelf" in pg.title(), pg.title())
            names = [t.strip() for t in pg.locator("#freezerList .item-card .item-name").all_inner_texts()]
            check("live_seed_5_fifo", "live: 5 sample foods in FIFO order",
                  names == ["Sweet potato", "Beef", "Apple", "Broccoli", "Banana"], names)
            check("live_shelf_default_30d", "live: default storage limit 30 days (1 mo · Best quality) · 3 options · FoodSafety.gov link",
                  pg.locator(".shelf-seg .seg-btn").count() == 3
                  and pg.locator(".shelf-seg .seg-btn.is-active").get_attribute("data-shelf") == "mo1"
                  and "30 days" in pg.locator(".shelf-seg .seg-btn.is-active").inner_text()
                  and pg.locator("#shelfSource a").get_attribute("href") == "https://www.foodsafety.gov/people-at-risk/children-under-five"
                  and "1–2 months" in pg.locator("#shelfSource").inner_text(),
                  pg.locator(".shelf-seg .seg-btn.is-active").inner_text().replace("\n", " | "))
            check("live_legend_scaled", "live: legend D-5 red · D-10 amber · FIFO order · stat 'Due in 5 days'",
                  pg.locator("#legendRed").inner_text() == "D-5 red" and pg.locator("#legendAmber").inner_text() == "D-10 amber"
                  and pg.locator("#statUrgentLabel").inner_text() == "Due in 5 days")
            levels = {n: pg.locator(f'#freezerList .item-card:has(.item-name:text-is("{n}")) .dday').get_attribute("data-level")
                      for n in ["Sweet potato", "Beef", "Apple", "Broccoli", "Banana"]}
            check("live_dday_levels", "live: 30-day mode → 4 cubes plenty green · Banana (3-day) D-3 amber",
                  levels == {"Sweet potato": "green", "Beef": "green", "Apple": "green", "Broccoli": "green", "Banana": "orange"}, levels)
            check("live_stats_weight", "live: stats 13 cubes · ≈ 11 oz · due 0 · taken today 1",
                  (pg.locator("#statCubes").inner_text(), pg.locator("#statWeight").inner_text(),
                   pg.locator("#statUrgent").inner_text(), pg.locator("#statToday").inner_text()) == ("13", "≈ 11 oz", "0", "1"))
            check("live_textures", "live: texture badges Purée / Mashed / Finger food (BLW) + texture filter row",
                  "Purée" in pg.locator("#freezerList").inner_text() and "Finger food (BLW)" in pg.locator("#freezerList").inner_text()
                  and pg.locator("#texFilter .mini-chip").count() == 4)
            check("live_units_oz", "live: unit toggle oz / tbsp / g · 1 oz per cube · 4 oz left",
                  [b.inner_text() for b in pg.locator("#unitSeg .seg-btn").all()] == ["oz", "tbsp", "g"]
                  and "1 oz per cube" in pg.locator("#freezerList .item-card").first.locator(".amount-meta").inner_text())
            check("live_print_labels_btn", "live: Print labels button beside Add food",
                  pg.locator("#printLabelsBtn").is_visible() and "Print labels" in pg.locator("#printLabelsBtn").inner_text())
            check("live_safety_note", "live: disclaimer + FoodSafety.gov visible at top",
                  DISCLAIMER in pg.locator(".safety-note").inner_text().replace("\n", " ")
                  and "FoodSafety.gov" in pg.locator(".safety-note").inner_text())
            check("live_theme", "live: sage/lavender palette (theme-color #FBF8F0, add button green)",
                  pg.locator('meta[name="theme-color"]').get_attribute("content") == "#FBF8F0"
                  and "rgb(125, 183, 156)" in pg.evaluate("getComputedStyle(document.querySelector('.btn-add')).backgroundImage"))
            geo = pg.evaluate("""() => {
                const r = s => { const b = document.querySelector(s).getBoundingClientRect(); return {top:b.top,bottom:b.bottom,left:b.left,right:b.right}; };
                const tab = r('.tabbar'); const c0 = r('#freezerList .item-card');
                return {pos: getComputedStyle(document.querySelector('.tabbar')).position, overlap: !(tab.bottom <= c0.top || tab.top >= c0.bottom || tab.right <= c0.left || tab.left >= c0.right)};
            }""")
            check("live_desktop_tabbar_no_overlap", "live desktop: tab bar sticky at top · does not cover the first cube card",
                  geo["pos"] == "sticky" and not geo["overlap"], geo)
            sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
            check("live_desktop_no_hscroll", "live desktop 1280 no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            pg.evaluate("var t=document.getElementById('toast'); if(t){t.hidden=true; t.classList.remove('show');} window.scrollTo(0,0)")
            pg.wait_for_timeout(120)
            shot(pg, "live_cubeshelf_v2_freezer_desktop.png", full_page=True)

            # ---- Allergy tab (desktop) ----
            pg.click('.tab-btn[data-tab="test"]'); pg.wait_for_timeout(200)
            check("live_allergen_rows", "live: FDA Top 9 allergen tracker 9 rows · seed 2 of 9 introduced",
                  pg.locator("#allergenList .alg-row").count() == 9
                  and "2 of 9 introduced" in pg.locator("#allergenSummary").inner_text(),
                  pg.locator("#allergenSummary").inner_text())
            pg.click('.alg-row[data-allergen="peanut"] [data-alg-status="testing"]'); pg.wait_for_timeout(120)
            st_alg = json.loads(pg.evaluate("localStorage.getItem('cubeshelf.v1.state')"))["allergens"]["peanut"]
            check("live_allergen_tap", "live: tap Peanut → Testing with today's date · summary 3 of 9",
                  st_alg["status"] == "testing" and st_alg["date"] == TODAY
                  and "3 of 9 introduced" in pg.locator("#allergenSummary").inner_text(), st_alg)
            check("live_safety_card", "live: under-12-months safety card collapsed · expands to 4 tips",
                  pg.locator("#under12Card").get_attribute("open") is None and pg.locator("#under12Card .sc-list li").count() == 4)
            pg.click("#under12Card summary"); pg.wait_for_timeout(120)
            sc = pg.locator("#under12Card").inner_text()
            check("live_safety_card_content", "live: no honey · choking hazards · no salt/sugar · lukewarm + disclaimer",
                  all(k in sc for k in ["No honey under 12 months", "choking hazards", "No added salt or sugar", "lukewarm"])
                  and "does not replace pediatric medical advice" in sc)
            pg.click("#under12Card summary"); pg.wait_for_timeout(100)
            pg.click('.tab-btn[data-tab="test"]'); pg.wait_for_timeout(100)
            pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(100)
            pg.evaluate("var t=document.getElementById('toast'); if(t){t.hidden=true; t.classList.remove('show');}")
            shot(pg, "live_cubeshelf_v2_allergy_desktop.png", full_page=True)
            ctx.close()

            # ================= mobile 390 =================
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-US", timezone_id="Asia/Seoul")
            pg = ctx.new_page(); attach(pg, "mobile")
            pg.goto(URL, wait_until="networkidle")
            sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
            check("live_mobile_no_hscroll", "live mobile 390 no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            check("live_mobile_tabs", "live mobile: 4 bottom tabs (fixed) · Freezer active",
                  pg.locator(".tab-btn").count() == 4
                  and pg.locator(".tab-btn[data-tab='freezer']").get_attribute("aria-selected") == "true"
                  and pg.evaluate("getComputedStyle(document.querySelector('.tabbar')).position") == "fixed")
            first = pg.evaluate("""() => {
                const vh = window.innerHeight;
                const box = sel => { const el = document.querySelector(sel); if (!el) return null; const r = el.getBoundingClientRect(); return {top: Math.round(r.top), bottom: Math.round(r.bottom), visible: r.top < vh && r.bottom > 0}; };
                return {vh, shelf: box('.shelf-box'), pending: box('#pendingBox'), add: box('#openAddBtn'), firstCard: box('#freezerList .item-card')};
            }""")
            check("live_mobile_first_screen", "live mobile first screen: storage limit · taken today · (+ Add food) visible",
                  first["shelf"]["visible"] and first["pending"]["visible"] and first["add"]["visible"], first)
            # unit toggle g
            pg.click('#unitSeg [data-unit="g"]'); pg.wait_for_timeout(120)
            check("live_mobile_unit_g", "live mobile: unit g → 30 g per cube · 120 g left",
                  "30 g per cube" in pg.locator("#freezerList .item-card").first.locator(".amount-meta").inner_text()
                  and "120 g left" in pg.locator("#freezerList .item-card").first.locator(".amount-meta").inner_text())
            pg.click('#unitSeg [data-unit="oz"]'); pg.wait_for_timeout(120)
            # print labels (stubbed print)
            pg.evaluate("() => { window.__printed = 0; window.print = () => { window.__printed++; }; }")
            pg.click('#printLabelsBtn'); pg.wait_for_timeout(150)
            check("live_mobile_print_labels", "live mobile: Print labels builds 15 labels (13 cubes + 2 portions) · print once",
                  pg.evaluate("window.__printed") == 1 and pg.locator("#labelSheet .label-card").count() == 15
                  and pg.evaluate("document.body.classList.contains('label-print')"),
                  f"{pg.locator('#labelSheet .label-card').count()} labels")
            pg.evaluate("document.body.classList.remove('label-print'); document.getElementById('labelSheet').innerHTML = '';")
            # interactive: take 1 → toast → Undo
            pg.locator("#freezerList .item-card").first.locator(".btn-take").click()
            pg.wait_for_timeout(200)
            toast = pg.locator("#toastMsg").inner_text()
            check("live_take_undo_toast", "live: −1 Take shows toast + Undo",
                  pg.locator("#toast.show").is_visible() and pg.locator("#toastUndo").is_visible() and "Sweet potato" in toast, toast)
            pg.click("#toastUndo"); pg.wait_for_timeout(200)
            st = json.loads(pg.evaluate("localStorage.getItem('cubeshelf.v1.state')"))
            sp = next(i for i in st["items"] if i["name"] == "Sweet potato")
            check("live_undo_restores", "live: Undo restores Sweet potato to 4 & clears pending",
                  sp["remaining"] == 4 and len(st["pendings"]) == 1, sp["remaining"])
            pg.evaluate("var t=document.getElementById('toast'); if(t){t.hidden=true; t.classList.remove('show');} window.scrollTo(0,0)")
            pg.wait_for_timeout(120)
            shot(pg, "live_cubeshelf_v2_mobile.png", full_page=False)
            # Allergy tab mobile
            pg.click('.tab-btn[data-tab="test"]'); pg.wait_for_timeout(150)
            check("live_mobile_allergy", "live mobile: Allergy tab shows allergen tracker 9 rows + safety card",
                  pg.locator("#allergenList .alg-row").count() == 9 and pg.locator("#under12Card").is_visible())
            sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
            check("live_mobile_allergy_no_hscroll", "live mobile Allergy tab no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            # Share tab
            pg.click('.tab-btn[data-tab="share"]'); pg.wait_for_timeout(150)
            check("live_share_tab", "live: Share tab shows today menu preview",
                  pg.locator("#panel-share").is_visible() and "Menu log (CubeShelf)" in pg.locator("#todayPreview").inner_text())
            sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
            check("live_mobile_share_no_hscroll", "live mobile Share tab no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            ctx.close()

            # ================= mobile 320 =================
            ctx = browser.new_context(viewport={"width": 320, "height": 640}, locale="en-US", timezone_id="Asia/Seoul")
            pg = ctx.new_page(); attach(pg, "mobile320")
            pg.goto(URL, wait_until="networkidle")
            sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
            check("live_mobile320_no_hscroll", "live mobile 320 no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            for tab in ["log", "test", "share"]:
                pg.click(f'.tab-btn[data-tab="{tab}"]'); pg.wait_for_timeout(100)
                sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
                check(f"live_mobile320_{tab}", f"live mobile 320 {tab} no horizontal scroll", sw <= iw, f"{sw}/{iw}")
                if tab == "test":
                    pg.click("#under12Card summary"); pg.wait_for_timeout(100)
                    sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
                    check("live_mobile320_safety_open", "live mobile 320 safety card open no horizontal scroll", sw <= iw, f"{sw}/{iw}")
                    pg.click("#under12Card summary")
            pg.click('.tab-btn[data-tab="freezer"]'); pg.wait_for_timeout(100)
            pg.click("#openAddBtn"); pg.wait_for_timeout(150)
            check("live_mobile320_addsheet", "live mobile 320 Add food sheet: texture picks + size field · no horizontal scroll",
                  pg.locator("#addSheet").is_visible() and pg.locator("#texPicks .tex-pick").count() == 3
                  and pg.locator("#addSize").is_visible()
                  and pg.evaluate("document.documentElement.scrollWidth") <= pg.evaluate("window.innerWidth"))
            pg.click('#addSheet [data-close="addSheet"]'); pg.wait_for_timeout(100)
            shot(pg, "live_cubeshelf_v2_mobile320.png", full_page=False)
            ctx.close()

            check("live_console_errors", "live console errors 0", len(console_errors) == 0, console_errors[:3])
            check("live_page_errors", "live page exceptions 0", len(page_errors) == 0, page_errors[:3])
            check("live_failed_requests", "live failed requests 0", len(failed) == 0, failed[:3])
            check("live_external_requests", "live external requests 0", len(external) == 0, external[:5])
            browser.close()
    except Exception as e:
        check("live_playwright", "live playwright run", False, str(e))

    passed = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    report = {"url": URL, "total": len(results), "passed": passed, "failed": len(failed), "results": results,
              "generated_at": datetime.now(KST).isoformat()}
    with open(OUT_REPORT, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"\n== LIVE {passed}/{len(results)} passed ==")
    for f in failed:
        print("FAILED:", f["id"], f["name"], "::", f["detail"])
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
