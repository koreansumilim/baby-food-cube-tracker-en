#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CubeShelf — Baby Food Cube & Freezer Inventory Tracker
Local Playwright end-to-end verification.
Run from the project root:
    python3 tests/verify.py
"""
import json
import os
import socket
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPORT_PATH = os.path.join(HERE, "report.json")
DEPLOY_URL = "https://koreansumilim.github.io/baby-food-cube-tracker-en/"
DISCLAIMER = "This tool is for organization only and does not replace pediatric medical advice."
STORAGE_KEY = "cubeshelf.v1.state"

BUNDLED_LIBS = "/workspace/.local/chromium-deps/root/usr/lib/x86_64-linux-gnu"
if os.path.isdir(BUNDLED_LIBS):
    cur = os.environ.get("LD_LIBRARY_PATH", "")
    if BUNDLED_LIBS not in cur:
        os.environ["LD_LIBRARY_PATH"] = BUNDLED_LIBS + (":" + cur if cur else "")

from playwright.sync_api import sync_playwright  # noqa: E402

KST = timezone(timedelta(hours=9))
TODAY_DT = datetime.now(KST)
TODAY = TODAY_DT.strftime("%Y-%m-%d")


def d(offset):
    return (TODAY_DT + timedelta(days=offset)).strftime("%Y-%m-%d")


def fmt_md(iso):
    y, m, dd = iso.split("-")
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(m) - 1] + " " + str(int(dd))


results = []
metrics = {}


def check(cid, name, cond, detail=""):
    ok = bool(cond)
    results.append({"id": cid, "name": name, "ok": ok, "detail": str(detail)[:500]})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid} — {name}" + (f" :: {detail}" if detail else ""))
    return ok


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close(); return port


class _QuietHandler(__import__("http.server", fromlist=["SimpleHTTPRequestHandler"]).SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    import functools
    import threading
    from http.server import ThreadingHTTPServer
    port = free_port()
    handler = functools.partial(_QuietHandler, directory=ROOT)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{port}"


class Tracker:
    def __init__(self, base):
        self.base = base
        self.console_errors = []
        self.page_errors = []
        self.failed_requests = []
        self.external_requests = []
        self.requests = []

    def attach(self, page, label=""):
        page.on("console", lambda m: self.console_errors.append(f"{label}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: self.page_errors.append(f"{label}: {e}"))
        page.on("requestfailed", lambda r: self.failed_requests.append(f"{label}: {r.url} ({r.failure})"))
        def on_req(r):
            url = r.url
            self.requests.append(url)
            if not (url.startswith(self.base) or url.startswith("data:") or url.startswith("blob:")):
                (self.external_requests.append(f"{label}: {url}") if ("goatcounter" not in url and "gc.zgo.at" not in url) else None)
        page.on("request", on_req)


def get_state(pg):
    return json.loads(pg.evaluate(f"localStorage.getItem('{STORAGE_KEY}')"))


def card_names(pg):
    return [t.strip() for t in pg.locator("#freezerList .item-card .item-name").all_inner_texts()]


def card(pg, name):
    return pg.locator(f'#freezerList .item-card:has(.item-name:text-is("{name}"))')


def toast_text(pg):
    return pg.locator("#toastMsg").inner_text().strip()


def close_sheets(pg):
    pg.evaluate("document.querySelectorAll('.sheet-overlay').forEach(o => o.hidden = true); document.body.classList.remove('sheet-open');")


def run():
    srv, base = start_server()
    tracker = Tracker(base)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ---------------- static files via HTTP ----------------
            for f, ctype in [("", "text/html"), ("styles.css", "text/css"), ("app.js", "javascript"),
                             ("config.js", "javascript"), ("manifest.webmanifest", "json"),
                             ("previews/og.png", "image/png"), ("icons/icon-192.png", "image/png"),
                             ("icons/icon-512.png", "image/png"), ("icons/apple-touch-icon.png", "image/png"),
                             ("icons/favicon-32.png", "image/png"), ("robots.txt", "text/plain"), ("sitemap.xml", "xml")]:
                try:
                    with urllib.request.urlopen(base + "/" + f, timeout=10) as r:
                        body = r.read()
                    ok = r.status == 200 and len(body) > 0
                    check(f"http_{f or 'index'}", f"local HTTP 200 · {f or 'index.html'}", ok, f"{r.status} {len(body)}b")
                except Exception as e:
                    check(f"http_{f or 'index'}", f"local HTTP 200 · {f or 'index.html'}", False, str(e))

            manifest = json.loads(urllib.request.urlopen(base + "/manifest.webmanifest", timeout=10).read().decode())
            check("manifest_pwa", "manifest: standalone · CubeShelf · icons 192/512 · lang en",
                  manifest.get("display") == "standalone" and manifest.get("name", "").startswith("CubeShelf")
                  and any(i.get("sizes") == "192x192" for i in manifest.get("icons", []))
                  and any(i.get("sizes") == "512x512" for i in manifest.get("icons", []))
                  and manifest.get("start_url") == "./" and manifest.get("lang") == "en",
                  json.dumps(manifest, ensure_ascii=False)[:200])
            sitemap = urllib.request.urlopen(base + "/sitemap.xml", timeout=10).read().decode()
            check("sitemap_url", "sitemap.xml: deploy URL + lastmod", DEPLOY_URL in sitemap and "<lastmod>2026-12-24</lastmod>" in sitemap)
            robots = urllib.request.urlopen(base + "/robots.txt", timeout=10).read().decode()
            check("robots", "robots.txt: Allow + Sitemap", "Allow: /" in robots and DEPLOY_URL + "sitemap.xml" in robots)

            # =========================================================
            # Mobile context 390
            # =========================================================
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True,
                                      locale="en-US", timezone_id="Asia/Seoul")
            ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            pg = ctx.new_page()
            tracker.attach(pg, "mobile")
            pg.goto(base + "/", wait_until="networkidle")

            # ---- head / SEO / meta ----
            head = pg.evaluate("document.head.innerHTML")
            title = pg.title()
            desc = pg.locator('meta[name="description"]').get_attribute("content") or ""
            kw = pg.locator('meta[name="keywords"]').get_attribute("content") or ""
            check("title", "title: CubeShelf · Baby Food · Tracker", "CubeShelf" in title and "Baby Food" in title and "Inventory Tracker" in title, title)
            check("meta_desc", "description: baby food cubes · D-day · allergy · CSV · localStorage",
                  all(k in desc for k in ["baby food cubes", "D-day", "allergy", "CSV", "localStorage"]))
            check("meta_keywords", "keywords: baby food cube tracker · 3-day allergy trial · pediatrician food diary",
                  all(k in kw for k in ["baby food cube tracker", "3-day allergy trial", "pediatrician food diary"]))
            check("meta_canonical", "canonical = deploy URL", pg.locator('link[rel="canonical"]').get_attribute("href") == DEPLOY_URL)
            check("meta_verification", "google-site-verification meta present",
                  pg.locator('meta[name="google-site-verification"]').get_attribute("content") == "mgAqCzNkf-Hafx-MFRhesnmiX5JUXHTx2pTtI01GIb0")
            check("meta_og", "OG/Twitter: title · image(previews/og.png) · url",
                  pg.locator('meta[property="og:image"]').get_attribute("content") == DEPLOY_URL + "previews/og.png"
                  and pg.locator('meta[property="og:url"]').get_attribute("content") == DEPLOY_URL
                  and pg.locator('meta[name="twitter:card"]').get_attribute("content") == "summary_large_image")
            check("meta_robots", "robots meta index,follow + html lang=en", pg.get_attribute("html", "lang") == "en"
                  and pg.locator('meta[name="robots"]').get_attribute("content") == "index, follow")
            check("manifest_link", "manifest link + apple-touch-icon", pg.locator('link[rel="manifest"]').get_attribute("href") == "manifest.webmanifest"
                  and pg.locator('link[rel="apple-touch-icon"]').get_attribute("href") == "icons/apple-touch-icon.png")
            check("pwa_meta", "apple-mobile-web-app-capable + theme-color #FBF8F0", "apple-mobile-web-app-capable" in head
                  and pg.locator('meta[name="theme-color"]').get_attribute("content") == "#FBF8F0")

            # ---- JSON-LD vs FAQ ----
            ld_texts = pg.locator('script[type="application/ld+json"]').all_inner_texts()
            ld = json.loads(ld_texts[0])
            graph = ld.get("@graph", [])
            webapp = next((g for g in graph if g.get("@type") == "WebApplication"), None)
            faqpage = next((g for g in graph if g.get("@type") == "FAQPage"), None)
            check("jsonld_webapp", "JSON-LD WebApplication: free · LifestyleApplication · en-US · USD 0",
                  bool(webapp) and webapp.get("applicationCategory") == "LifestyleApplication"
                  and webapp.get("inLanguage") == "en-US" and webapp.get("offers", {}).get("price") == "0"
                  and webapp.get("offers", {}).get("priceCurrency") == "USD")
            faq_nodes = []
            for el in pg.locator(".faq-item").all():
                q = el.locator("summary").inner_text().strip()
                a = el.locator("p").text_content().strip()
                faq_nodes.append({"q": q, "a": a})
            ld_faq = [{"q": x["name"], "a": x["acceptedAnswer"]["text"]} for x in (faqpage or {}).get("mainEntity", [])]
            check("faq_count", "FAQ 11 questions", len(faq_nodes) == 11, len(faq_nodes))
            check("faq_new_questions", "FAQ includes FDA Top 9 · print freezer labels · oz / tbsp / g",
                  any("FDA Top 9" in f["q"] for f in faq_nodes)
                  and any("print freezer labels" in f["q"] for f in faq_nodes)
                  and any("oz, tbsp, or grams" in f["q"] for f in faq_nodes))
            if faq_nodes != ld_faq:
                for i, (a, b) in enumerate(zip(faq_nodes, ld_faq)):
                    if a != b:
                        print("FAQ MISMATCH", i, "\n  visible:", a, "\n  jsonld :", b)
            check("faq_jsonld_match", "JSON-LD FAQ == visible FAQ 11 (question & answer exact)", faq_nodes == ld_faq)
            check("faq_closed_default", "FAQ collapsed by default", all(not el.get_attribute("open") for el in pg.locator(".faq-item").all()))

            # ---- safety note / disclaimer ----
            safety = pg.locator(".safety-note").inner_text()
            check("safety_note", "top safety note always visible with exact disclaimer",
                  DISCLAIMER in safety.replace("\n", " ") and "CDC/AAP" in safety, safety[:160])
            footer = pg.locator(".footer-note").inner_text()
            check("footer_disclaimer", "footer disclaimer exact", DISCLAIMER in footer.replace("\n", " "))
            for tab in ["log", "test", "share", "freezer"]:
                pg.click(f'.tab-btn[data-tab="{tab}"]')
                if not pg.locator(".safety-note").is_visible():
                    check("safety_all_tabs", "safety note visible on every tab", False, tab)
                    break
            else:
                check("safety_all_tabs", "safety note visible on every tab", True, "4 tabs")

            # ---- seed render: FIFO, D-day, stats ----
            names = card_names(pg)
            check("seed_count", "first visit sample data: 5 foods", len(names) == 5, names)
            check("seed_fifo_order", "FIFO sort: oldest frozen first (Sweet potato → Beef → Apple → Broccoli → Banana)",
                  names == ["Sweet potato", "Beef", "Apple", "Broccoli", "Banana"], names)
            check("seed_shelf_default", "default storage limit: 30 days (1 mo · Best quality) active · 3 options",
                  pg.locator(".shelf-seg .seg-btn").count() == 3
                  and pg.locator(".shelf-seg .seg-btn.is-active").get_attribute("data-shelf") == "mo1"
                  and "30 days" in pg.locator(".shelf-seg .seg-btn.is-active").inner_text()
                  and "Best quality" in pg.locator(".shelf-seg .seg-btn.is-active").inner_text()
                  and get_state(pg)["settings"]["shelfLife"] == "mo1")
            check("shelf_options_labels", "options: 30 days (1 mo · Best quality) · 60 days (2 mo · FoodSafety.gov) · 14 days (Short)",
                  [b.get_attribute("aria-label") for b in pg.locator(".shelf-seg .seg-btn").all()] ==
                  ["30 days (1 mo · Best quality)", "60 days (2 mo · FoodSafety.gov)", "14 days (Short)"],
                  [b.get_attribute("aria-label") for b in pg.locator(".shelf-seg .seg-btn").all()])
            check("shelf_official_source", "FoodSafety.gov source link + 1–2 days fridge · 1–2 months freezer",
                  pg.locator('#shelfSource a').get_attribute('href') == 'https://www.foodsafety.gov/people-at-risk/children-under-five'
                  and '1–2 days' in pg.locator('#shelfSource').inner_text() and '1–2 months' in pg.locator('#shelfSource').inner_text(),
                  pg.locator('#shelfSource').inner_text())
            check("legend_scales", "legend scales with limit: D-5 red · D-10 amber · FIFO order",
                  pg.locator("#legendRed").inner_text() == "D-5 red" and pg.locator("#legendAmber").inner_text() == "D-10 amber"
                  and "FIFO order" in pg.locator(".signal-legend").inner_text())
            check("seed_dday", "30-day mode: Sweet potato D-24 · Beef D-27 · Apple D-29 · Broccoli D-30 all plenty green",
                  all(card(pg, n).locator(".dday").get_attribute("data-level") == "green"
                      and "plenty" in card(pg, n).locator(".dday").inner_text()
                      for n in ["Sweet potato", "Beef", "Apple", "Broccoli"])
                  and "D-24 · plenty" in card(pg, "Sweet potato").locator(".dday").inner_text(),
                  card(pg, "Sweet potato").locator(".dday").inner_text())
            check("seed_direct_item", "fresh food (Banana) badge + 3-day D-3 amber",
                  "Fresh · not a cube" in card(pg, "Banana").inner_text()
                  and card(pg, "Banana").locator(".dday").get_attribute("data-level") == "orange"
                  and "3-day limit" in card(pg, "Banana").inner_text(),
                  card(pg, "Banana").inner_text()[:180])
            check("seed_stats", "summary stats: 13 cubes · ≈ 11 oz · 0 due in 5 days · 1 taken today",
                  (pg.locator("#statCubes").inner_text(), pg.locator("#statWeight").inner_text(), pg.locator("#statUrgent").inner_text(), pg.locator("#statToday").inner_text()) == ("13", "≈ 11 oz", "0", "1")
                  and pg.locator("#statUrgentLabel").inner_text() == "Due in 5 days",
                  (pg.locator("#statCubes").inner_text(), pg.locator("#statWeight").inner_text(), pg.locator("#statUrgent").inner_text(), pg.locator("#statToday").inner_text()))
            check("seed_textures", "seed texture badges: Purée · Mashed · Finger food (BLW)",
                  "Purée" in card(pg, "Sweet potato").inner_text() and "Mashed" in card(pg, "Apple").inner_text()
                  and "Finger food (BLW)" in card(pg, "Broccoli").inner_text())
            check("seed_units_oz", "default unit oz: 1 oz per cube · 4 oz left · unit toggle oz active",
                  "1 oz per cube" in card(pg, "Sweet potato").locator(".amount-meta").inner_text()
                  and "4 oz left" in card(pg, "Sweet potato").locator(".amount-meta").inner_text()
                  and pg.locator("#unitSeg .seg-btn.is-active").inner_text() == "oz"
                  and [b.inner_text() for b in pg.locator("#unitSeg .seg-btn").all()] == ["oz", "tbsp", "g"])
            check("seed_cat_colors", "5 category color classes (grain · protein · veggie · fruit · fruit)",
                  all(card(pg, n).get_attribute("class").find("cat-" + c) >= 0 for n, c in
                      [("Sweet potato", "grain"), ("Beef", "protein"), ("Broccoli", "veggie"), ("Apple", "fruit"), ("Banana", "fruit")]))
            check("seed_pending", "Taken today (Broccoli): 4 intake buttons",
                  pg.locator("#pendingBox").is_visible() and pg.locator("#pendingList .intake-btn").count() == 4
                  and "Broccoli" in pg.locator("#pendingList").inner_text())

            # ---- tabs ----
            check("tabbar", "bottom tab bar 4 tabs (Freezer · Log · Allergy · Share)", pg.locator(".tab-btn").count() == 4
                  and pg.locator(".tab-btn[data-tab='freezer']").get_attribute("aria-selected") == "true")
            pg.click('.tab-btn[data-tab="log"]')
            check("tab_log", "Log tab: pending intake box + Apple in log list",
                  pg.locator("#panel-log").is_visible() and pg.locator("#logPendingBox").is_visible()
                  and "Apple" in pg.locator("#logList").inner_text())
            pg.click('.tab-btn[data-tab="test"]')
            check("tab_test", "Allergy tab: 2 sample trials (Sweet potato 3 days complete / Beef in progress)",
                  pg.locator("#panel-test").is_visible() and pg.locator(".test-card").count() == 2
                  and "3 days complete" in pg.locator(".test-card").nth(0).inner_text()
                  and "In progress 1/3 days" in pg.locator(".test-card").nth(1).inner_text())
            pg.click('.tab-btn[data-tab="share"]')
            check("tab_share", "Share tab: today's menu preview + shopping preview",
                  pg.locator("#panel-share").is_visible() and "Menu log (CubeShelf)" in pg.locator("#todayPreview").inner_text()
                  and "Apple (1 left)" in pg.locator("#shoppingPreview").inner_text())
            pg.click('.tab-btn[data-tab="freezer"]')

            # ---- shelf-life basis switch (FoodSafety.gov) ----
            pg.click('.shelf-seg [data-shelf="mo2"]')
            pg.wait_for_timeout(120)
            check("shelf_mo2", "60-day FoodSafety.gov: Sweet potato D-54 plenty · legend D-7 red / D-14 amber · stat label scales",
                  card(pg, "Sweet potato").locator(".dday").get_attribute("data-level") == "green"
                  and "D-54 · plenty" in card(pg, "Sweet potato").locator(".dday").inner_text()
                  and pg.locator("#legendRed").inner_text() == "D-7 red" and pg.locator("#legendAmber").inner_text() == "D-14 amber"
                  and pg.locator("#statUrgentLabel").inner_text() == "Due in 7 days",
                  card(pg, "Sweet potato").locator(".dday").inner_text())
            check("shelf_mo2_persist", "storage limit choice persisted (mo2)", get_state(pg)["settings"]["shelfLife"] == "mo2")
            pg.click('.shelf-seg [data-shelf="d14"]')
            pg.wait_for_timeout(120)
            check("shelf_d14", "14-day short: Sweet potato D-8 plenty · legend D-2 red / D-4 amber",
                  card(pg, "Sweet potato").locator(".dday").get_attribute("data-level") == "green"
                  and "D-8 · plenty" in card(pg, "Sweet potato").locator(".dday").inner_text()
                  and pg.locator("#legendRed").inner_text() == "D-2 red" and pg.locator("#legendAmber").inner_text() == "D-4 amber")
            check("shelf_direct_unchanged", "fresh food (Banana) keeps its own 3-day limit (D-3 amber)",
                  card(pg, "Banana").locator(".dday").get_attribute("data-level") == "orange")
            pg.click('.shelf-seg [data-shelf="mo1"]')
            pg.wait_for_timeout(120)
            check("shelf_mo1_back", "back to 30-day default: Sweet potato D-24 plenty · due 0",
                  card(pg, "Sweet potato").locator(".dday").get_attribute("data-level") == "green" and pg.locator("#statUrgent").inner_text() == "0")
            check("shelf_thresholds_config", "thresholds scale per mode: 30d red5/amber10 · 60d red7/amber14 · 14d red2/amber4",
                  pg.evaluate("window.CUBESHELF_CONFIG.shelfLife.options.map(o => [o.mode, o.days, o.red, o.amber])")
                  == [["mo1", 30, 5, 10], ["mo2", 60, 7, 14], ["d14", 14, 2, 4]])

            # ---- unit toggle (oz / tbsp / g) ----
            pg.click('#unitSeg [data-unit="tbsp"]')
            pg.wait_for_timeout(120)
            check("unit_tbsp", "unit tbsp: 2 tbsp per cube · 8 tbsp left · stat ≈ 22 tbsp",
                  "2 tbsp per cube" in card(pg, "Sweet potato").locator(".amount-meta").inner_text()
                  and "8 tbsp left" in card(pg, "Sweet potato").locator(".amount-meta").inner_text()
                  and pg.locator("#statWeight").inner_text() == "≈ 22 tbsp"
                  and get_state(pg)["settings"]["unit"] == "tbsp",
                  card(pg, "Sweet potato").locator(".amount-meta").inner_text())
            pg.click('#unitSeg [data-unit="g"]')
            pg.wait_for_timeout(120)
            check("unit_g", "unit g: 30 g per cube · 120 g left · stat ≈ 330 g",
                  "30 g per cube" in card(pg, "Sweet potato").locator(".amount-meta").inner_text()
                  and "120 g left" in card(pg, "Sweet potato").locator(".amount-meta").inner_text()
                  and pg.locator("#statWeight").inner_text() == "≈ 330 g"
                  and get_state(pg)["settings"]["unit"] == "g",
                  card(pg, "Sweet potato").locator(".amount-meta").inner_text())
            pg.click('#unitSeg [data-unit="oz"]')
            pg.wait_for_timeout(120)
            check("unit_oz_back", "unit back to oz: 1 oz per cube",
                  "1 oz per cube" in card(pg, "Sweet potato").locator(".amount-meta").inner_text()
                  and get_state(pg)["settings"]["unit"] == "oz")

            # ---- texture filter ----
            pg.click('#texFilter [data-tex-filter="finger"]')
            pg.wait_for_timeout(100)
            check("tex_filter_finger", "texture filter Finger food (BLW): Broccoli only", card_names(pg) == ["Broccoli"], card_names(pg))
            pg.click('#texFilter [data-tex-filter="puree"]')
            pg.wait_for_timeout(100)
            check("tex_filter_puree", "texture filter Purée: Sweet potato & Beef", set(card_names(pg)) == {"Sweet potato", "Beef"}, card_names(pg))
            pg.click('#texFilter [data-tex-filter="all"]')
            pg.wait_for_timeout(100)
            check("tex_filter_all", "texture filter All restores 5 foods", len(card_names(pg)) == 5, card_names(pg))

            # ---- printable freezer labels ----
            pg.evaluate("() => { window.__printed = 0; window.print = () => { window.__printed++; }; }")
            pg.click('#printLabelsBtn')
            pg.wait_for_timeout(150)
            label_count = pg.locator('#labelSheet .label-card').count()
            first_label = pg.locator('#labelSheet .label-card').first.inner_text()
            check("print_labels_build", "Print labels: sheet built for every cube/portion in freezer (13 cubes + 2 portions = 15) · window.print called once",
                  pg.evaluate("window.__printed") == 1 and label_count == 15
                  and pg.evaluate("document.body.classList.contains('label-print')")
                  and "label" in pg.locator('#labelSheet .ls-head').inner_text(), f"{label_count} labels")
            check("print_labels_content", "label has food name · Frozen date · Use by · amount · texture · count",
                  "Sweet potato" in first_label and f"Frozen {fmt_md(d(-6))}" in first_label
                  and f"Use by {fmt_md(d(24))}" in first_label
                  and "1 oz cube" in first_label and "Purée" in first_label and "1/4" in first_label,
                  first_label.replace("\n", " | "))
            check("print_labels_per_cube", "4 Sweet potato cubes → 4 labels (1/4 … 4/4) · screen hides sheet, print CSS shows grid",
                  pg.locator('#labelSheet .label-card').filter(has_text="Sweet potato").count() == 4
                  and "4/4" in pg.locator('#labelSheet .label-card').filter(has_text="Sweet potato").last.inner_text()
                  and pg.evaluate("getComputedStyle(document.getElementById('labelSheet')).display") == "none")
            pg.evaluate("document.body.classList.remove('label-print'); document.getElementById('labelSheet').innerHTML = '';")

            # ---- pending intake separation ----
            pg.locator("#pendingList .pending-row").filter(has_text="Broccoli").locator('[data-intake="all"]').click()
            pg.wait_for_timeout(120)
            st = get_state(pg)
            broc = next(i for i in st["items"] if i["name"] == "Broccoli")
            check("pending_resolve", "choosing intake clears pending + creates log",
                  pg.locator("#pendingBox").is_hidden() and any(l["itemName"] == "Broccoli" and l["intake"] == "all" and l["date"] == TODAY for l in st["logs"]))
            check("pending_stock_separate", "intake log does not touch stock again (Broccoli stays 4)", broc["remaining"] == 4, broc["remaining"])
            check("pending_toast", "intake toast", "Broccoli" in toast_text(pg) and "Ate all" in toast_text(pg), toast_text(pg))

            # ---- take -1 + undo toast ----
            card(pg, "Sweet potato").locator(".btn-take").click()
            pg.wait_for_timeout(120)
            st = get_state(pg)
            potato = next(i for i in st["items"] if i["name"] == "Sweet potato")
            check("take_decrement", "−1 Take: stock 4→3 + pending created + 3s Undo toast",
                  potato["remaining"] == 3 and any(p["itemName"] == "Sweet potato" for p in st["pendings"])
                  and pg.locator("#toast.show").is_visible() and pg.locator("#toastUndo").is_visible()
                  and "Sweet potato · 1 taken" in toast_text(pg), toast_text(pg))
            pg.click("#toastUndo")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            potato = next(i for i in st["items"] if i["name"] == "Sweet potato")
            check("take_undo", "Undo toast: stock 3→4 restored + pending removed",
                  potato["remaining"] == 4 and not any(p["itemName"] == "Sweet potato" for p in st["pendings"]))
            card(pg, "Sweet potato").locator(".btn-take").click()
            pg.wait_for_timeout(100)
            pg.locator("#pendingList .pending-row").filter(has_text="Sweet potato").locator('[data-intake="refused"]').click()
            pg.wait_for_timeout(120)
            st = get_state(pg)
            check("intake_refused", "log Refused after taking: stock stays 3 · refused log created",
                  next(i for i in st["items"] if i["name"] == "Sweet potato")["remaining"] == 3
                  and any(l["itemName"] == "Sweet potato" and l["intake"] == "refused" and l["date"] == TODAY for l in st["logs"]))

            # ---- consume last cube → finished list + undo + restore ----
            card(pg, "Apple").locator(".btn-take").click()
            pg.wait_for_timeout(120)
            st = get_state(pg)
            apple = next(i for i in st["items"] if i["name"] == "Apple")
            check("consume_last", "last cube finished: Apple leaves freezer list + Finished section + Undo toast",
                  apple["remaining"] == 0 and apple["consumedAt"] and "Apple" not in card_names(pg)
                  and pg.locator("#consumedSec").is_visible() and "Apple" in pg.locator("#consumedList").inner_text()
                  and pg.locator("#toastUndo").is_visible(), toast_text(pg))
            pg.click("#toastUndo")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            apple = next(i for i in st["items"] if i["name"] == "Apple")
            check("consume_undo", "Finish Undo: Apple remaining back to 1 + shown in freezer again",
                  apple["remaining"] == 1 and apple["consumedAt"] is None and "Apple" in card_names(pg))
            card(pg, "Apple").locator(".btn-take").click()
            pg.wait_for_timeout(120)
            pg.wait_for_timeout(3000)
            check("toast_autohide", "Undo toast auto-hides after 3s", pg.locator("#toast.show").count() == 0, toast_text(pg))
            pg.locator("#consumedList .consumed-row").filter(has_text="Apple").locator(".btn-restore").click()
            pg.wait_for_timeout(150)
            st = get_state(pg)
            apple = next(i for i in st["items"] if i["name"] == "Apple")
            check("restore_from_list", "Restore button in Finished list: Apple back with 1",
                  apple["remaining"] == 1 and apple["consumedAt"] is None and "Apple" in card_names(pg)
                  and "Apple" not in pg.locator("#consumedList").inner_text())

            pg.locator("#pendingList .pending-row").filter(has_text="Apple").locator('[data-intake="half"]').click()
            pg.wait_for_timeout(120)

            # ---- delete item via detail sheet + undo + restore ----
            card(pg, "Banana").locator(".btn-more").click()
            pg.wait_for_timeout(120)
            check("detail_sheet", "food detail sheet: Banana · fresh food · 2 / 2 left",
                  pg.locator("#itemSheet").is_visible() and "Banana" in pg.locator("#itemSheetTitle").inner_text()
                  and "Fresh food" in pg.locator("#itemSheetBody").inner_text() and "2 / 2" in pg.locator("#itemSheetBody").inner_text())
            pg.click("#itemDeleteBtn")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            banana = next(i for i in st["items"] if i["name"] == "Banana")
            check("delete_item", "delete food: removed from freezer + listed as Deleted + Undo toast",
                  banana["deletedAt"] is not None and "Banana" not in card_names(pg)
                  and "Deleted" in pg.locator("#consumedList").inner_text() and pg.locator("#toastUndo").is_visible())
            pg.click("#toastUndo")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            banana = next(i for i in st["items"] if i["name"] == "Banana")
            check("delete_undo", "Delete Undo: Banana remaining 2 restored", banana["deletedAt"] is None and banana["remaining"] == 2 and "Banana" in card_names(pg))
            card(pg, "Banana").locator(".btn-more").click()
            pg.wait_for_timeout(100)
            pg.click("#itemDeleteBtn")
            pg.wait_for_timeout(3500)
            pg.locator("#consumedList .consumed-row").filter(has_text="Banana").locator(".btn-restore").click()
            pg.wait_for_timeout(150)
            st = get_state(pg)
            banana = next(i for i in st["items"] if i["name"] == "Banana")
            check("delete_restore_list", "Deleted list Restore returns Banana with 2", banana["deletedAt"] is None and banana["remaining"] == 2 and "Banana" in card_names(pg))

            # ---- add item (cube) ----
            pg.click("#openAddBtn")
            pg.wait_for_timeout(120)
            pg.click("#addSubmit")
            pg.wait_for_timeout(80)
            check("add_empty_error", "error shown when adding without a name", pg.locator("#addError").is_visible() and "name" in pg.locator("#addError").inner_text().lower())
            pg.click('#quickNames [data-q="Carrot"]')
            check("add_quickname_cat", "quick name auto-selects category (Carrot → Veggies)",
                  pg.locator('#catPicks .cat-pick[data-cat="veggie"]').get_attribute("aria-pressed") == "true"
                  and pg.input_value("#addName") == "Carrot")
            check("add_tex_size_defaults", "add sheet defaults: texture Purée · size 1 oz ≈ 30 g",
                  pg.locator('#texPicks .tex-pick.is-active').inner_text().strip().endswith("Purée")
                  and pg.input_value("#addSize") == "1" and "30 g" in pg.locator("#addSizeEq").inner_text(),
                  (pg.locator('#texPicks .tex-pick.is-active').inner_text(), pg.input_value("#addSize"), pg.locator("#addSizeEq").inner_text()))
            pg.click('#texPicks [data-tex-pick="mashed"]')
            pg.fill("#addSize", "0.5")
            pg.wait_for_timeout(80)
            check("add_tex_pick", "texture tap: Mashed selected · size 0.5 oz ≈ 15 g",
                  pg.locator('#texPicks [data-tex-pick="mashed"]').get_attribute("aria-pressed") == "true"
                  and pg.locator('#texPicks [data-tex-pick="puree"]').get_attribute("aria-pressed") == "false"
                  and "15 g" in pg.locator("#addSizeEq").inner_text(), pg.locator("#addSizeEq").inner_text())
            for _ in range(3):
                pg.click("#countMinus")
            pg.fill("#addDate", d(-2))
            pg.fill("#addMemo", "Small portions")
            pg.click("#addSubmit")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            carrot = next((i for i in st["items"] if i["name"] == "Carrot"), None)
            check("add_cube", "add cube: Carrot 3 · veggie · mashed · 0.5 oz (15 g) · frozen 2 days ago · note saved",
                  carrot is not None and carrot["kind"] == "cube" and carrot["total"] == 3 and carrot["remaining"] == 3
                  and carrot["category"] == "veggie" and carrot["frozenDate"] == d(-2) and carrot["memo"] == "Small portions"
                  and carrot["texture"] == "mashed" and carrot["grams"] == 15, carrot)
            names = card_names(pg)
            check("add_fifo_position", "FIFO re-sort: Carrot (frozen 2 days ago) after Beef, before Apple", names.index("Carrot") == names.index("Beef") + 1, names)
            check("add_card_dday", "Carrot D-28 plenty green card (30-day mode)",
                  card(pg, "Carrot").locator(".dday").get_attribute("data-level") == "green"
                  and "D-28 · plenty" in card(pg, "Carrot").locator(".dday").inner_text(),
                  card(pg, "Carrot").locator(".dday").inner_text())
            check("add_card_tex_amount", "Carrot card shows Mashed badge · 0.5 oz per cube · 1.5 oz left",
                  "Mashed" in card(pg, "Carrot").locator(".tex-badge").inner_text()
                  and "0.5 oz per cube" in card(pg, "Carrot").locator(".amount-meta").inner_text()
                  and "1.5 oz left" in card(pg, "Carrot").locator(".amount-meta").inner_text(),
                  card(pg, "Carrot").locator(".amount-meta").inner_text())

            # ---- add direct item ----
            pg.click("#openAddBtn")
            pg.wait_for_timeout(120)
            pg.click('#addSheet .seg-btn[data-kind="direct"]')
            pg.fill("#addName", "Puffs")
            pg.click('#catPicks .cat-pick[data-cat="snack"]')
            pg.fill("#addCount", "2")
            pg.select_option("#addShelfDays", "5")
            pg.fill("#addDate", TODAY)
            pg.click("#addSubmit")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            rice = next((i for i in st["items"] if i["name"] == "Puffs"), None)
            check("add_direct", "fresh food added: Puffs 2 · snack · 5-day limit · kind=direct",
                  rice is not None and rice["kind"] == "direct" and rice["total"] == 2 and rice["category"] == "snack" and rice["shelfDays"] == 5)
            check("add_direct_card", "Puffs card: fresh badge · D-5 plenty green",
                  "Fresh · not a cube" in card(pg, "Puffs").inner_text() and card(pg, "Puffs").locator(".dday").get_attribute("data-level") == "green",
                  card(pg, "Puffs").locator(".dday").inner_text())

            # ---- category filter ----
            pg.click('#catFilter [data-cat="fruit"]')
            pg.wait_for_timeout(100)
            fruit_names = card_names(pg)
            check("cat_filter_fruit", "category filter (Fruit): Apple & Banana only", set(fruit_names) == {"Apple", "Banana"}, fruit_names)
            pg.click('#catFilter [data-cat="all"]')
            pg.wait_for_timeout(100)
            check("cat_filter_all", "category All restores 7 foods", len(card_names(pg)) == 7, card_names(pg))

            # ---- reload persistence ----
            reloaded = False
            for _attempt in range(3):
                try:
                    pg.reload(wait_until="networkidle", timeout=20000)
                    pg.wait_for_selector("#freezerList .item-card", timeout=15000)
                    reloaded = True; break
                except Exception:
                    time.sleep(0.5)
                    try:
                        pg.goto(base + "/", wait_until="networkidle", timeout=20000)
                        pg.wait_for_selector("#freezerList .item-card", timeout=15000)
                        reloaded = True; break
                    except Exception:
                        time.sleep(0.5)
            check("reload_ok", "reload succeeds", reloaded)
            check("persist_reload", "localStorage persists after reload (7 foods incl. Carrot & Puffs)",
                  len(card_names(pg)) == 7 and "Carrot" in card_names(pg) and "Puffs" in card_names(pg), card_names(pg))

            # =============== FDA Top 9 allergen tracker & under-12 safety ===============
            pg.click('.tab-btn[data-tab="test"]')
            pg.wait_for_timeout(120)
            check("allergen_rows", "FDA Top 9 allergen tracker: 9 rows (Milk … Sesame)",
                  pg.locator("#allergenList .alg-row").count() == 9
                  and pg.locator("#allergenList .alg-name").first.inner_text().strip().endswith("Milk")
                  and "Sesame" in pg.locator("#allergenList .alg-name").last.inner_text(),
                  [x.strip() for x in pg.locator("#allergenList .alg-name").all_inner_texts()])
            check("allergen_status_buttons", "each row has Not tried / Testing / Safe so far / Watch",
                  [b.inner_text().strip() for b in pg.locator('.alg-row[data-allergen="milk"] .alg-btn').all()]
                  == ["Not tried", "Testing", "Safe so far", "Watch"])
            check("allergen_seed", "seed allergens: Milk safe so far · Egg testing · summary 2 of 9 introduced",
                  "is-active" in pg.locator('.alg-row[data-allergen="milk"] .alg-safe').get_attribute("class")
                  and "is-active" in pg.locator('.alg-row[data-allergen="egg"] .alg-testing').get_attribute("class")
                  and "2 of 9 introduced" in pg.locator("#allergenSummary").inner_text()
                  and pg.input_value('.alg-row[data-allergen="milk"] .alg-date') == d(-12),
                  pg.locator("#allergenSummary").inner_text())
            pg.click('.alg-row[data-allergen="peanut"] [data-alg-status="testing"]')
            pg.wait_for_timeout(120)
            pa = get_state(pg)["allergens"]["peanut"]
            check("allergen_status_tap", "one-tap status: Peanut → Testing · date auto-set to today · summary 3 of 9",
                  pa["status"] == "testing" and pa["date"] == TODAY
                  and "3 of 9 introduced" in pg.locator("#allergenSummary").inner_text()
                  and "is-active" in pg.locator('.alg-row[data-allergen="peanut"] .alg-testing').get_attribute("class"), pa)
            pg.click('.alg-row[data-allergen="peanut"] [data-alg-status="safe"]')
            pg.wait_for_timeout(100)
            pg.click('.alg-row[data-allergen="sesame"] [data-alg-status="watch"]')
            pg.wait_for_timeout(120)
            check("allergen_safe_watch", "Peanut → Safe so far · Sesame → Watch · summary counts update",
                  get_state(pg)["allergens"]["peanut"]["status"] == "safe" and get_state(pg)["allergens"]["sesame"]["status"] == "watch"
                  and "2 safe so far" in pg.locator("#allergenSummary").inner_text()
                  and "1 watch" in pg.locator("#allergenSummary").inner_text(),
                  pg.locator("#allergenSummary").inner_text())
            pg.fill('.alg-row[data-allergen="wheat"] .alg-date', d(-3))
            pg.dispatch_event('.alg-row[data-allergen="wheat"] .alg-date', "change")
            pg.wait_for_timeout(120)
            wh = get_state(pg)["allergens"]["wheat"]
            check("allergen_date", "date entry sets Wheat · Testing with the chosen date",
                  wh["status"] == "testing" and wh["date"] == d(-3), wh)
            pg.click('.alg-row[data-allergen="sesame"] [data-alg-status="not_tried"]')
            pg.wait_for_timeout(100)
            check("allergen_reset", "Not tried clears status and date", get_state(pg)["allergens"]["sesame"] == {"status": "not_tried", "date": ""})
            pg.click('.alg-row[data-allergen="sesame"] [data-alg-status="watch"]')
            pg.wait_for_timeout(100)

            check("safety_card", "under-12-months safety card collapsed on load",
                  pg.locator("#under12Card").get_attribute("open") is None
                  and "Safety check" in pg.locator("#under12Card summary").inner_text()
                  and "Under 12 months" in pg.locator("#under12Card summary").inner_text())
            pg.click("#under12Card summary")
            pg.wait_for_timeout(100)
            sc = pg.locator("#under12Card").inner_text()
            check("safety_card_content", "4 safety tips: no honey · choking hazards · no salt/sugar · thaw/reheat & lukewarm",
                  all(k in sc for k in ["No honey under 12 months", "choking hazards", "No added salt or sugar", "lukewarm"])
                  and pg.locator("#under12Card .sc-list li").count() == 4
                  and "does not replace pediatric medical advice" in sc
                  and pg.locator('#under12Card a').first.get_attribute('href') == 'https://www.foodsafety.gov/people-at-risk/children-under-five')
            pg.click("#under12Card summary")
            pg.wait_for_timeout(80)

            # =============== Allergy trial ===============
            pg.fill("#testName", "Egg yolk")
            pg.fill("#testStart", d(-2))
            pg.click("#testStartBtn")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            egg = next((t for t in st["tests"] if t["ingredient"] == "Egg yolk"), None)
            check("test_start", "start 3-day trial: Egg yolk · 3 empty days created",
                  egg is not None and egg["startDate"] == d(-2) and len(egg["days"]) == 3 and pg.locator(".test-card").count() == 3,
                  pg.locator("#testCount").inner_text())
            egg_card = pg.locator(".test-card").filter(has_text="Egg yolk")
            check("test_new_status", "new trial status: In progress 0/3 days · Day 1 button",
                  "In progress 0/3 days" in egg_card.inner_text() and egg_card.locator('[data-test-day="1"]').count() == 1)

            egg_card.locator('[data-test-day="1"]').click()
            pg.wait_for_timeout(120)
            check("day_sheet", "day record sheet: Egg yolk · Day 1 title and date",
                  pg.locator("#daySheet").is_visible() and "Egg yolk" in pg.locator("#daySheetSub").inner_text()
                  and "Day 1" in pg.locator("#daySheetTitle").inner_text())
            pg.click('#dayIntake [data-day-intake="all"]')
            pg.click('#dayReaction [data-day-reaction="none"]')
            pg.click('#dayPref [data-day-pref="like"]')
            pg.fill("#dayMemo", "Ate yolk happily")
            pg.click("#daySaveBtn")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            egg = next(t for t in st["tests"] if t["ingredient"] == "Egg yolk")
            check("day1_save", "Day 1 saved: Ate all · No reaction · Loved it · note",
                  egg["days"]["1"] == {"intake": "all", "reaction": "none", "pref": "like", "memo": "Ate yolk happily"})
            egg_card = pg.locator(".test-card").filter(has_text="Egg yolk")
            check("day1_status", "after Day 1: In progress 1/3 days · button shows Ate all · No reaction",
                  "In progress 1/3 days" in egg_card.inner_text() and "Ate all" in egg_card.locator('[data-test-day="1"]').inner_text()
                  and "No reaction" in egg_card.locator('[data-test-day="1"]').inner_text())
            egg_card.locator('[data-test-day="2"]').click()
            pg.wait_for_timeout(120)
            pg.click('#dayIntake [data-day-intake="half"]')
            pg.click('#dayReaction [data-day-reaction="rash"]')
            pg.click('#dayPref [data-day-pref="dislike"]')
            pg.fill("#dayMemo", "Red spots on cheek")
            pg.click("#daySaveBtn")
            pg.wait_for_timeout(150)
            egg_card = pg.locator(".test-card").filter(has_text="Egg yolk")
            check("day2_alert", "Day 2 rash → status Reaction logged + conclusion mentions pediatrician + is-alert",
                  "Reaction logged" in egg_card.inner_text() and "Rash" in egg_card.inner_text()
                  and "pediatrician" in egg_card.locator(".test-conclusion").inner_text()
                  and "is-alert" in egg_card.locator(".test-conclusion").get_attribute("class"),
                  egg_card.locator(".test-conclusion").inner_text())
            egg_card.locator('[data-test-day="3"]').click()
            pg.wait_for_timeout(100)
            pg.click('#dayIntake [data-day-intake="little"]')
            pg.click("#daySaveBtn")
            pg.wait_for_timeout(100)
            check("day_validation", "saving with intake only asks for reaction (not saved)",
                  pg.locator("#daySheet").is_visible() and "choose both" in toast_text(pg), toast_text(pg))
            pg.click('#daySheet [data-close="daySheet"]')
            pg.wait_for_timeout(100)

            egg_card = pg.locator(".test-card").filter(has_text="Egg yolk")
            egg_card.locator('[data-order="-1"]').click()
            pg.wait_for_timeout(120)
            order = [t["ingredient"] for t in get_state(pg)["tests"]]
            check("test_reorder_up", "trial order ▲ up: Egg yolk moves to 2nd", order == ["Sweet potato", "Egg yolk", "Beef"], order)
            check("test_order_display", "card order label updates (Order 2)",
                  "Order 2" in pg.locator(".test-card").nth(1).inner_text())
            pg.locator(".test-card").nth(1).locator('[data-order="1"]').click()
            pg.wait_for_timeout(120)
            order = [t["ingredient"] for t in get_state(pg)["tests"]]
            check("test_reorder_down", "trial order ▼ down: original order restored", order == ["Sweet potato", "Beef", "Egg yolk"], order)

            # ---- summary view ----
            pg.click("#openSummaryBtn")
            pg.wait_for_timeout(150)
            summ = pg.locator("#summaryContent").inner_text()
            check("summary_open", "pediatrician summary opens",
                  pg.locator("#summarySheet").is_visible() and "Baby Food Allergy Trial Summary" in summ)
            check("summary_content", "summary: ordered foods · daily intake/reaction/preference/notes · final status",
                  "1. Sweet potato" in summ and "2. Beef" in summ and "3. Egg yolk" in summ
                  and "Day 2" in summ and "Rash" in summ and "Red spots on cheek" in summ and "3 days complete" in summ
                  and "Reaction logged" in summ and "pediatrician" in summ)
            check("summary_recent", "summary: foods offered in the last 14 days",
                  "Foods offered in the last 14 days" in summ and "Sweet potato" in summ and "Broccoli" in summ)
            check("summary_allergens", "summary: FDA Top 9 allergens with status & dates",
                  "FDA Top 9 allergens" in summ and "Sesame · Watch" in summ and "Peanut · Safe so far" in summ
                  and f"Wheat · Testing · {fmt_md(d(-3))}" in summ, summ[-400:])
            check("summary_disclaimer", "summary: disclaimer included", DISCLAIMER in summ.replace("\n", " "))

            with pg.expect_download(timeout=10000) as dl_info:
                pg.click('#summarySheet [data-action="download-allergy-csv"]')
            dl = dl_info.value
            csv_path = os.path.join(HERE, "_tmp_allergy.csv")
            dl.save_as(csv_path)
            csv_text = open(csv_path, encoding="utf-8-sig").read()
            os.remove(csv_path)
            check("csv_filename", "CSV filename: cubeshelf_allergy_trials_today.csv",
                  dl.suggested_filename == f"cubeshelf_allergy_trials_{TODAY}.csv", dl.suggested_filename)
            lines = [l for l in csv_text.splitlines() if l.strip()]
            check("csv_header", "CSV header: Order · Food · Start date · Final status + Day 1–3 columns",
                  lines and lines[0].startswith('"Order","Food","Start date","Final status"')
                  and lines[0].count("reaction") == 3 and lines[0].count("notes") == 3, lines[0][:180] if lines else "")
            check("csv_rows", "CSV 3 rows: Sweet potato complete / Beef in progress / Egg yolk reaction Day 2 Rash",
                  len(lines) == 4 and "3 days complete · no reactions" in lines[1]
                  and "In progress (1/3 days)" in lines[2] and "Reaction logged: Day 2 Rash" in lines[3]
                  and "Red spots on cheek" in lines[3] and "Ate yolk happily" in lines[3])
            pg.click('#summarySheet [data-close="summarySheet"]')
            pg.wait_for_timeout(100)

            # =============== Share: today menu / shopping / copy ===============
            pg.click('.tab-btn[data-tab="share"]')
            pg.wait_for_timeout(100)
            pg.fill("#babyName", "Mia")
            pg.wait_for_timeout(100)
            today_prev = pg.locator("#todayPreview").inner_text()
            check("share_today_preview", "today menu preview: baby name · today's logs (Apple Half · Sweet potato Refused · Broccoli Ate all)",
                  "Baby: Mia" in today_prev and "Apple" in today_prev and "Half" in today_prev
                  and "Sweet potato" in today_prev and "Refused" in today_prev and "Broccoli" in today_prev and "Ate all" in today_prev,
                  today_prev[:180])
            pg.click('[data-action="copy-today"]')
            pg.wait_for_timeout(300)
            clip = pg.evaluate("navigator.clipboard.readText()")
            check("share_copy_today", "Copy today's menu → clipboard text + toast",
                  "Menu log (CubeShelf)" in clip and "Apple" in clip and "Broccoli" in clip and "copied" in toast_text(pg), toast_text(pg))

            shopping_prev = pg.locator("#shoppingPreview").inner_text()
            check("share_shopping_preview", "shopping preview: low stock (Apple 1 left) · foods to introduce (Egg yolk)",
                  "Apple (1 left)" in shopping_prev and "Egg yolk" in shopping_prev, shopping_prev[:180])
            pg.fill("#shopInput", "Brown rice flour")
            pg.click('#shopForm button[type="submit"]')
            pg.wait_for_timeout(120)
            check("shopping_add", "shopping note added: stored · shown · in preview",
                  "Brown rice flour" in pg.locator("#shopManual").inner_text() and "Brown rice flour" in pg.locator("#shoppingPreview").inner_text()
                  and any(s["text"] == "Brown rice flour" for s in get_state(pg)["shopping"]))
            pg.click('[data-action="copy-shopping"]')
            pg.wait_for_timeout(300)
            clip = pg.evaluate("navigator.clipboard.readText()")
            check("share_copy_shopping", "Copy shopping list → clipboard with low stock + manual note",
                  "Apple (1 left)" in clip and "Brown rice flour" in clip and "shopping list" in clip)
            pg.locator("#shopManual .manual-del").first.click()
            pg.wait_for_timeout(100)
            check("shopping_remove", "shopping note ✕ removes it", "Brown rice flour" not in pg.locator("#shopManual").inner_text())

            # =============== Backup / restore / clear / reseed ===============
            with pg.expect_download(timeout=10000) as dl_info:
                pg.click('[data-action="backup"]')
            dl = dl_info.value
            bak_path = os.path.join(HERE, "_tmp_backup.json")
            dl.save_as(bak_path)
            backup = json.load(open(bak_path, encoding="utf-8"))
            check("backup_filename", "JSON backup filename: cubeshelf_backup_today.json", dl.suggested_filename == f"cubeshelf_backup_{TODAY}.json", dl.suggested_filename)
            check("backup_content", "JSON backup content: app=cubeshelf · items/logs/tests/settings/allergens",
                  backup.get("app") == "cubeshelf" and len(backup["state"]["items"]) == 7
                  and len(backup["state"]["logs"]) >= 4 and len(backup["state"]["tests"]) == 3
                  and backup["state"]["settings"]["babyName"] == "Mia"
                  and backup["state"]["allergens"]["peanut"]["status"] == "safe")

            pg.click('[data-action="clear-all"]')
            pg.wait_for_timeout(150)
            st = get_state(pg)
            check("clear_all", "Clear everything: 0 items · empty state + Undo toast",
                  len(st["items"]) == 0 and pg.locator("#freezerList .item-card").count() == 0 and pg.locator("#toastUndo").is_visible())
            pg.click("#toastUndo")
            pg.wait_for_timeout(150)
            st = get_state(pg)
            check("clear_undo", "Clear Undo: 7 items restored", len(st["items"]) == 7, len(st["items"]))

            pg.set_input_files("#restoreInput", bak_path)
            pg.wait_for_timeout(350)
            st = get_state(pg)
            check("restore_backup", "restore backup file: 7 items · 3 trials · allergens · baby name + toast",
                  len(st["items"]) == 7 and len(st["tests"]) == 3 and st["settings"]["babyName"] == "Mia"
                  and st["allergens"]["peanut"]["status"] == "safe" and st["allergens"]["sesame"]["status"] == "watch"
                  and "Backup restored" in toast_text(pg), toast_text(pg))
            bad_path = os.path.join(HERE, "_tmp_bad.json")
            open(bad_path, "w", encoding="utf-8").write("{ not valid json")
            pg.set_input_files("#restoreInput", bad_path)
            pg.wait_for_timeout(250)
            check("restore_invalid", "invalid file shows message + keeps existing data",
                  "not a CubeShelf backup file" in toast_text(pg) and len(get_state(pg)["items"]) == 7, toast_text(pg))
            os.remove(bad_path); os.remove(bak_path)

            pg.click('[data-action="reseed"]')
            pg.wait_for_timeout(150)
            st = get_state(pg)
            check("reseed", "Reset to sample data: 5 items · 2 trials · seed allergens (Milk safe, Egg testing)",
                  len(st["items"]) == 5 and len(st["tests"]) == 2 and len(st["allergens"]) == 9
                  and st["allergens"]["milk"]["status"] == "safe" and st["allergens"]["egg"]["status"] == "testing"
                  and st["allergens"]["peanut"]["status"] == "not_tried", len(st["items"]))

            # =============== slots default (disabled) ===============
            pg.click('.tab-btn[data-tab="freezer"]')
            pg.wait_for_timeout(100)
            tip_text = pg.locator("#tipCard").inner_text()
            check("tip_default", "default: affiliate off → tips card only (no link, no disclosure)",
                  pg.locator("#tipCard").is_visible() and "Prep check" in tip_text and "Get your freezer labels ready" in tip_text
                  and pg.locator("#tipCard a").count() == 0 and pg.locator("#tipCard .ad-disclosure").count() == 0
                  and pg.locator("#tipCard .tip-list li").count() == 4, tip_text[:120])
            pg.click('.tab-btn[data-tab="share"]')
            pg.wait_for_timeout(100)
            guide_text = pg.locator("#guideSlot").inner_text()
            check("guide_default", "default: printable PDF slot shows non-clickable placeholder pointing to Print labels",
                  pg.locator("#guideSlot").is_visible() and "Print labels" in guide_text and pg.locator("#guideSlot a").count() == 0)
            check("guide_config_slots", "config.js has affiliate & guide slots (default enabled:false, empty url)",
                  pg.evaluate("window.CUBESHELF_CONFIG.affiliate.enabled === false && window.CUBESHELF_CONFIG.guide.enabled === false && window.CUBESHELF_CONFIG.affiliate.url === '' && window.CUBESHELF_CONFIG.guide.url === ''"))

            # =============== mobile layout & touch (390) ===============
            pg.click('.tab-btn[data-tab="freezer"]')
            pg.wait_for_timeout(100)
            sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
            check("mobile_no_hscroll_freezer", "mobile 390 Freezer no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            for tab in ["log", "test", "share"]:
                pg.click(f'.tab-btn[data-tab="{tab}"]')
                pg.wait_for_timeout(80)
                sw = pg.evaluate("document.documentElement.scrollWidth"); iw = pg.evaluate("window.innerWidth")
                check(f"mobile_no_hscroll_{tab}", f"mobile 390 {tab} no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            pg.click('.tab-btn[data-tab="freezer"]')
            pg.wait_for_timeout(80)
            heights = pg.evaluate("""() => {
                const h = sel => { const el = document.querySelector(sel); return el ? Math.round(el.getBoundingClientRect().height) : 0; };
                return { take: h('.btn-take'), more: h('.btn-more'), intake: h('#pendingList .intake-btn'), add: h('.btn-add'), tab: h('.tab-btn'), chip: h('.mini-chip'), seg: h('.seg-btn') };
            }""")
            metrics["touch_heights"] = heights
            check("touch_targets", "one-hand big buttons: Take ≥52 · Add ≥56 · tab ≥52 · filter ≥40 · segment ≥44",
                  heights["take"] >= 52 and heights["more"] >= 52 and heights["add"] >= 56 and heights["tab"] >= 52 and heights["chip"] >= 40 and heights["seg"] >= 44,
                  heights)
            first = pg.evaluate("""() => {
                const vh = window.innerHeight;
                const box = sel => { const el = document.querySelector(sel); if (!el) return null; const r = el.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), visible: r.top < vh && r.bottom > 0 }; };
                return { vh, add: box('#openAddBtn'), shelf: box('.shelf-box'), pending: box('#pendingBox'), firstCard: box('#freezerList .item-card') };
            }""")
            metrics["first_screen"] = first
            check("mobile_first_screen", "mobile first screen: storage limit · taken today · (+ Add food) visible",
                  first["shelf"]["visible"] and first["pending"]["visible"] and first["add"]["visible"], first)

            os.makedirs(os.path.join(ROOT, "previews"), exist_ok=True)
            pg.evaluate("var t=document.getElementById('toast'); t.hidden=true; t.classList.remove('show'); window.scrollTo(0,0)")
            pg.screenshot(path=os.path.join(ROOT, "previews", "mobile_freezer.png"))
            pg.click('.tab-btn[data-tab="test"]'); pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(ROOT, "previews", "mobile_test.png"), full_page=True)
            pg.click("#openSummaryBtn"); pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(ROOT, "previews", "mobile_summary.png"))
            pg.click('#summarySheet [data-close="summarySheet"]')
            pg.click('.tab-btn[data-tab="share"]'); pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(ROOT, "previews", "mobile_share.png"), full_page=True)
            pg.click('.tab-btn[data-tab="freezer"]'); pg.wait_for_timeout(100)
            pg.click("#openAddBtn"); pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(ROOT, "previews", "mobile_add_sheet.png"))
            close_sheets(pg)
            ctx.close()

            # =========================================================
            # Small mobile 320px
            # =========================================================
            ctx320 = browser.new_context(viewport={"width": 320, "height": 640}, locale="en-US", timezone_id="Asia/Seoul")
            pg320 = ctx320.new_page()
            tracker.attach(pg320, "mobile320")
            pg320.goto(base + "/", wait_until="networkidle")
            sw = pg320.evaluate("document.documentElement.scrollWidth"); iw = pg320.evaluate("window.innerWidth")
            check("mobile320_no_hscroll_freezer", "mobile 320 Freezer no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            for tab in ["log", "test", "share"]:
                pg320.click(f'.tab-btn[data-tab="{tab}"]')
                pg320.wait_for_timeout(80)
                sw = pg320.evaluate("document.documentElement.scrollWidth"); iw = pg320.evaluate("window.innerWidth")
                check(f"mobile320_no_hscroll_{tab}", f"mobile 320 {tab} no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            pg320.click('.tab-btn[data-tab="freezer"]'); pg320.wait_for_timeout(80)
            pg320.screenshot(path=os.path.join(ROOT, "previews", "mobile_320_freezer.png"))
            pg320.click("#openAddBtn"); pg320.wait_for_timeout(150)
            sw = pg320.evaluate("document.documentElement.scrollWidth"); iw = pg320.evaluate("window.innerWidth")
            check("mobile320_no_hscroll_addsheet", "mobile 320 Add food sheet no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            pg320.screenshot(path=os.path.join(ROOT, "previews", "mobile_320_add_sheet.png"))
            close_sheets(pg320)
            ctx320.close()

            # =========================================================
            # Mock-enabled config context (slots active)
            # =========================================================
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-US", timezone_id="Asia/Seoul")
            pg2 = ctx2.new_page()
            tracker.attach(pg2, "mock-enabled")
            mock_cfg = """
            window.CUBESHELF_CONFIG.affiliate.enabled = true;
            window.CUBESHELF_CONFIG.affiliate.url = 'https://example.com/MOCKCUBESHELF';
            window.CUBESHELF_CONFIG.guide.enabled = true;
            window.CUBESHELF_CONFIG.guide.url = 'https://example.com/cubeshelf-labels.pdf';
            """
            pg2.route("**/config.js", lambda route: route.fulfill(status=200, content_type="application/javascript",
                      body="/* mock */\n" + open(os.path.join(ROOT, "config.js"), encoding="utf-8").read() + "\n" + mock_cfg))
            pg2.goto(base + "/", wait_until="networkidle")
            tip_link = pg2.locator("#tipCard a.tip-cta")
            disclosure = pg2.locator("#tipCard .ad-disclosure")
            check("tip_enabled", "affiliate enabled=true mock: tip card link (target=_blank, rel=sponsored noopener) + 11px disclosure",
                  tip_link.count() == 1 and tip_link.get_attribute("href") == "https://example.com/MOCKCUBESHELF"
                  and tip_link.get_attribute("target") == "_blank" and tip_link.get_attribute("rel") == "sponsored noopener"
                  and disclosure.count() == 1 and "affiliate" in disclosure.inner_text().lower()
                  and disclosure.evaluate("el => getComputedStyle(el).fontSize") == "11px")
            pg2.click('.tab-btn[data-tab="share"]')
            pg2.wait_for_timeout(120)
            g_link = pg2.locator("#guideSlot a.guide-cta")
            check("guide_enabled", "guide enabled=true mock: printable PDF link (target=_blank, rel=noopener)",
                  g_link.count() == 1 and g_link.get_attribute("href") == "https://example.com/cubeshelf-labels.pdf"
                  and g_link.get_attribute("target") == "_blank" and g_link.get_attribute("rel") == "noopener")
            ctx2.close()

            # =========================================================
            # Legacy v1 localStorage migration (std7 / home14)
            # =========================================================
            ctxL = browser.new_context(viewport={"width": 390, "height": 844}, locale="en-US", timezone_id="Asia/Seoul")
            pgL = ctxL.new_page()
            tracker.attach(pgL, "legacy")
            pgL.goto(base + "/", wait_until="networkidle")
            legacy = pgL.evaluate("""() => {
                const st = JSON.parse(localStorage.getItem('cubeshelf.v1.state'));
                st.settings = { shelfLife: 'home14', babyName: 'Mia' };
                st.items = st.items.map(i => { const c = Object.assign({}, i); delete c.grams; delete c.texture; return c; });
                delete st.allergens; st.version = 1;
                return st;
            }""")
            pgL.evaluate("(v) => localStorage.setItem('cubeshelf.v1.state', JSON.stringify(v))", legacy)
            pgL.reload(wait_until="networkidle")
            stL = get_state(pgL)
            check("migrate_home14", "legacy home14 → d14 · items get 30 g default & no texture · allergens initialised · babyName kept",
                  stL["settings"]["shelfLife"] == "d14" and stL["version"] == 2 and stL["settings"]["babyName"] == "Mia"
                  and all(i["grams"] == 30 and i["texture"] == "" for i in stL["items"])
                  and len(stL["allergens"]) == 9 and stL["allergens"]["milk"]["status"] == "not_tried"
                  and pgL.locator(".shelf-seg .seg-btn.is-active").get_attribute("data-shelf") == "d14",
                  stL["settings"])
            legacy["settings"]["shelfLife"] = "std7"
            pgL.evaluate("(v) => localStorage.setItem('cubeshelf.v1.state', JSON.stringify(v))", legacy)
            pgL.reload(wait_until="networkidle")
            check("migrate_std7", "legacy std7 → mo1 (30-day default) without error",
                  get_state(pgL)["settings"]["shelfLife"] == "mo1"
                  and pgL.locator(".shelf-seg .seg-btn.is-active").get_attribute("data-shelf") == "mo1"
                  and pgL.locator("#freezerList .item-card").count() == 5)
            legacy["settings"]["shelfLife"] = "unknown-mode"
            pgL.evaluate("(v) => localStorage.setItem('cubeshelf.v1.state', JSON.stringify(v))", legacy)
            pgL.reload(wait_until="networkidle")
            check("migrate_unknown", "unknown storage mode falls back to default (mo1)",
                  get_state(pgL)["settings"]["shelfLife"] == "mo1")
            legacy_red = get_state(pgL)
            legacy_red["items"][0]["frozenDate"] = d(-26)
            pgL.evaluate("(v) => localStorage.setItem('cubeshelf.v1.state', JSON.stringify(v))", legacy_red)
            pgL.reload(wait_until="networkidle")
            check("threshold_30d_red", "30-day mode: cube frozen 26 days ago → D-4 red (threshold ≤5 days)",
                  card(pgL, "Sweet potato").locator(".dday").get_attribute("data-level") == "red"
                  and "D-4 · red" in card(pgL, "Sweet potato").locator(".dday").inner_text()
                  and pgL.locator("#statUrgent").inner_text() == "1",
                  card(pgL, "Sweet potato").locator(".dday").inner_text())
            pgL.click('.tab-btn[data-tab="share"]')
            pgL.wait_for_timeout(120)
            check("share_best_used_today", "today's menu lists 'Best used today' red cubes (Sweet potato D-4)",
                  "Best used today: Sweet potato (D-4)" in pgL.locator("#todayPreview").inner_text(),
                  pgL.locator("#todayPreview").inner_text()[:220])
            ctxL.close()

            # =========================================================
            # Desktop context
            # =========================================================
            ctx3 = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US", timezone_id="Asia/Seoul")
            pg3 = ctx3.new_page()
            tracker.attach(pg3, "desktop")
            pg3.goto(base + "/", wait_until="networkidle")
            pg3.evaluate("var t=document.getElementById('toast'); if(t){t.hidden=true; t.classList.remove('show');}")
            check("desktop_cards", "desktop 1280: 5 sample cubes · horizontal cards (item-actions on right)",
                  pg3.locator("#freezerList .item-card").count() == 5
                  and pg3.locator("#freezerList .item-card").first.evaluate("el => getComputedStyle(el).flexDirection") == "row")
            geo = pg3.evaluate("""() => {
                const r = s => { const el = document.querySelector(s); const b = el.getBoundingClientRect(); return {top:b.top,bottom:b.bottom,left:b.left,right:b.right}; };
                const tab = r('.tabbar'); const card0 = r('#freezerList .item-card');
                const overlap = !(tab.bottom <= card0.top || tab.top >= card0.bottom || tab.right <= card0.left || tab.left >= card0.right);
                return {tab, card0, pos: getComputedStyle(document.querySelector('.tabbar')).position, overlap};
            }""")
            check("desktop_tabbar_no_overlap", "desktop 1280: tab bar is sticky at the top and does not overlap the first cube card",
                  geo["pos"] == "sticky" and not geo["overlap"] and geo["tab"]["bottom"] <= geo["card0"]["top"],
                  geo)
            pg3.screenshot(path=os.path.join(ROOT, "previews", "desktop_freezer.png"), full_page=True)
            pg3.click('.tab-btn[data-tab="test"]'); pg3.wait_for_timeout(150)
            pg3.screenshot(path=os.path.join(ROOT, "previews", "desktop_test.png"), full_page=True)
            pg3.click("#openSummaryBtn"); pg3.wait_for_timeout(150)
            pg3.screenshot(path=os.path.join(ROOT, "previews", "desktop_summary.png"))
            close_sheets(pg3)
            sw = pg3.evaluate("document.documentElement.scrollWidth"); iw = pg3.evaluate("window.innerWidth")
            check("desktop_no_hscroll", "desktop no horizontal scroll", sw <= iw, f"{sw}/{iw}")
            pg3.locator(".faq-item summary").first.click()
            pg3.wait_for_timeout(80)
            check("faq_open", "FAQ expands on tap", pg3.locator(".faq-item").first.get_attribute("open") is not None)
            ctx3.close()

            # OG image 1200x630 from the top of the desktop page
            ctx4 = browser.new_context(viewport={"width": 1200, "height": 630}, locale="en-US", timezone_id="Asia/Seoul")
            pg4 = ctx4.new_page()
            pg4.goto(base + "/", wait_until="networkidle")
            pg4.evaluate("var t=document.getElementById('toast'); if(t){t.hidden=true; t.classList.remove('show');} var tb=document.querySelector('.tabbar'); if(tb){tb.style.display='none';} window.scrollTo(0,0)")
            pg4.screenshot(path=os.path.join(ROOT, "previews", "og.png"))
            ctx4.close()

            # =========================================================
            # Network hygiene
            # =========================================================
            check("console_errors", "console errors 0", len(tracker.console_errors) == 0, tracker.console_errors[:3])
            check("page_errors", "page exceptions 0", len(tracker.page_errors) == 0, tracker.page_errors[:3])
            check("failed_requests", "failed resources 0", len(tracker.failed_requests) == 0, tracker.failed_requests[:3])
            check("external_requests", "external requests 0 (local/data/blob excluded)", len(tracker.external_requests) == 0, tracker.external_requests[:5])
            metrics["request_count"] = len(tracker.requests)

            browser.close()
    finally:
        try:
            srv.shutdown(); srv.server_close()
        except Exception:
            pass

    passed = sum(1 for r in results if r["ok"])
    failed = [r for r in results if not r["ok"]]
    report = {"total": len(results), "passed": passed, "failed": len(failed), "results": results,
              "metrics": metrics, "generated_at": datetime.now(KST).isoformat(), "today": TODAY}
    with open(REPORT_PATH, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print(f"\n== {passed}/{len(results)} passed ==")
    if failed:
        for f in failed:
            print("FAILED:", f["id"], f["name"], "::", f["detail"])
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(run())
