import re
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# Paste the real inRiver URL that already worked for you here.
INRIVER_URL = "https://portal2-prod1a-use.productmarketingcloud.com/app/dashboard"
PROFILE_DIR = Path.home() / ".inriver_query_profile"
LOGIN_TIMEOUT_MS = 300_000
ACTION_TIMEOUT_MS = 15_000


def first_visible(*locators):
    for locator in locators:
        try:
            if locator.count() and locator.first.is_visible():
                return locator.first
        except Exception:
            pass
    return None


def click_text(page, text, exact=True):
    loc = first_visible(
        page.get_by_role("button", name=text, exact=exact),
        page.get_by_role("option", name=text, exact=exact),
        page.get_by_text(text, exact=exact),
    )
    if not loc:
        raise RuntimeError(f"Could not find visible control: {text}")
    loc.click()


def open_query_editor(page):
    # Your dashboard uses an icon, not a visible 'Query Editor' text button.
    # Prefer accessible/title names when available.
    candidates = [
        page.get_by_role("button", name=re.compile(r"query", re.I)),
        page.locator('[title*="query" i]'),
        page.locator('[aria-label*="query" i]'),
        page.locator('[data-testid*="query" i]'),
    ]
    loc = first_visible(*candidates)
    if loc:
        loc.click()
    else:
        # Fallback for the top toolbar layout from the supplied dashboard screenshot.
        # This intentionally clicks only the top toolbar area near the Query Editor icon.
        page.mouse.click(page.viewport_size["width"] * 0.697, 46)

    page.get_by_text("Query Editor", exact=True).wait_for(
        state="visible", timeout=ACTION_TIMEOUT_MS
    )


def select_item(page):
    # Initial Query Editor: Entity Type | Equals | Select value
    click_text(page, "Select value", exact=True)
    click_text(page, "Item", exact=True)


def add_series_condition(page):
    # REQUIRED UI FLOW: Item -> click the LIST/FIELDS icon directly beside Item
    # -> condition row appears with Item Number -> choose Series #.
    item = page.get_by_text("Item", exact=True).first
    item.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
    ibox = item.bounding_box()
    if not ibox:
        raise RuntimeError("Could not locate Item control")

    # In the supplied UI the list/fields icon is the FIRST control immediately
    # to the right of the blue Item dropdown, before the chain/link icon.
    # Find the nearest clickable element to the right on the same row.
    candidates = page.locator('button:visible, [role="button"]:visible, a:visible')
    nearest = None
    nearest_dx = 10**9
    item_right = ibox["x"] + ibox["width"]
    item_cy = ibox["y"] + ibox["height"] / 2
    for i in range(candidates.count()):
        el = candidates.nth(i)
        try:
            bb = el.bounding_box()
            if not bb:
                continue
            cy = bb["y"] + bb["height"] / 2
            dx = bb["x"] - item_right
            if 0 <= dx <= 55 and abs(cy - item_cy) <= 20 and dx < nearest_dx:
                nearest = el
                nearest_dx = dx
        except Exception:
            pass

    if nearest is not None:
        nearest.click()
    else:
        # Last-resort geometry based on the screenshot: the icon center is ~25 px
        # to the right of the Item dropdown edge.
        page.mouse.click(item_right + 25, item_cy)

    # Do not continue until the condition row actually opens.
    # There are TWO exact "Item Number" elements after the condition menu opens:
    # 1) the condition-row link, 2) the menu item (#ItemNumber). Use the row link explicitly.
    item_number = page.get_by_role("link", name="Item Number", exact=True)
    item_number.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
    item_number.click()

    # Now select the actual Series # item from the portal menu.
    series_option = page.locator("#ItemSeriesNumber")
    if not series_option.count():
        series_option = page.get_by_text("Series #", exact=True).last
    series_option.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
    series_option.click()

def enter_series(page, series):
    click_text(page, "Enter value", exact=True)

    # Enter the Series value in the visible value input for the condition row.
    inputs = page.locator('input:visible')
    target = None
    for i in range(inputs.count() - 1, -1, -1):
        inp = inputs.nth(i)
        try:
            ph = (inp.get_attribute("placeholder") or "").lower()
            if "search" not in ph:
                target = inp
                break
        except Exception:
            pass
    if target is None:
        raise RuntimeError("Series value input did not appear")

    target.fill(series)

    # IMPORTANT: do not wait for a text node named B1010. In this inRiver UI
    # the entered value can remain inside the input/control and is not exposed
    # as page text. Verify by reading the input value instead.
    current = target.input_value().strip()
    if current.upper() != series.upper():
        raise RuntimeError(f"Series value was not entered correctly. Got: {current!r}")

    # Commit the value, then immediately continue to the Search-with-criteria icon.
    target.press("Enter")
    page.wait_for_timeout(400)

def search(page):
    # Screenshot-confirmed target: top-right magnifying-glass control.
    # Tooltip/accessible name is exactly "Search with these criteria".
    # Prefer this exact semantic target rather than any generic Search button.
    exact = page.get_by_title("Search with these criteria")
    if exact.count():
        exact.first.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
        exact.first.click()
        return

    exact = page.locator('[aria-label="Search with these criteria"]')
    if exact.count():
        exact.first.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
        exact.first.click()
        return

    exact = page.get_by_role("button", name="Search with these criteria", exact=True)
    if exact.count():
        exact.first.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
        exact.first.click()
        return

    # If the tooltip is rendered only after hover, target the Query Editor toolbar.
    title = page.get_by_text("Query Editor", exact=True).first
    title.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
    tb = title.bounding_box()
    if not tb:
        raise RuntimeError("Could not locate Query Editor toolbar")

    # Search icon shown in supplied screenshot is near the modal's top-right,
    # immediately before the save/floppy icon and notification/bell icon.
    buttons = page.locator('button:visible, [role="button"]:visible, a:visible')
    choices = []
    for i in range(buttons.count()):
        el = buttons.nth(i)
        try:
            bb = el.bounding_box()
            if not bb: continue
            if bb["y"] >= tb["y"] and bb["y"] <= tb["y"] + 95 and bb["x"] > tb["x"] + 500:
                txt = " ".join(filter(None, [el.get_attribute("title"), el.get_attribute("aria-label")]))
                if re.search(r"search.*criteria|search", txt, re.I):
                    el.click(); return
                choices.append((bb["x"], el))
        except Exception:
            pass

    # Last robust fallback: the magnifier is the leftmost of the 3 right-side
    # toolbar actions visible in the screenshot (search, save, bell).
    if choices:
        choices.sort(key=lambda x: x[0])
        choices[0][1].click()
        return

    raise RuntimeError('Could not find the "Search with these criteria" magnifying-glass icon')

def open_export_all(page):
    # Wait for actual result cards first.
    page.get_by_text(re.compile(r"B\d+-\d+", re.I)).first.wait_for(
        state="visible", timeout=30000
    )
    page.wait_for_timeout(600)

    # IMPORTANT: inRiver uses the same vertical-ellipsis icon on every product card.
    # The required menu is specifically: div.context-menu__wrapper.card-tools
    # -> div.context-menu__header.card-tools-header
    # -> svg[data-icon-name="ellipsisVertical"]
    header = page.locator('div.context-menu__wrapper.card-tools div.context-menu__header.card-tools-header').first
    header.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)

    ellipsis = header.locator('svg[data-icon-name="ellipsisVertical"]')
    if ellipsis.count():
        # SVG itself may not receive pointer events, so click its owning header.
        header.click()
    else:
        raise RuntimeError("Could not find toolbar ellipsisVertical icon in card-tools header")

    # Only proceed when that exact menu exposes Export all.
    export_all = page.get_by_text("Export all", exact=True)
    export_all.wait_for(state="visible", timeout=ACTION_TIMEOUT_MS)
    export_all.click()


# ===================== EXPORT TO EXCEL DIALOG =====================
# The dropdowns ("All selected", "[Select all]", "6 of 491 selected") are the
# jQuery multiple-select widget: .ms-parent > button.ms-choice + .ms-drop
# (.ms-search input, li.ms-select-all, li > label > input[type=checkbox]).
EXPORT_FIELDS = [
    "ItemNumber",
    "ItemType",
    "ItemStatus",
    "ItemConsumerDescription",
    "ItemComponentQuantity",
    "ItemAssembledKitOrder",
]
DEBUG_DIR = Path(__file__).parent


def _vis(loc):
    out = []
    for i in range(loc.count()):
        try:
            if loc.nth(i).is_visible():
                out.append(loc.nth(i))
        except Exception:
            pass
    return out


def export_scope(page):
    """Dialog may live in the main page or inside an iframe. Return that frame."""
    end = time.time() + 30
    while time.time() < end:
        for fr in page.frames:
            try:
                if _vis(fr.get_by_text("Languages", exact=True)) and _vis(fr.get_by_text("Fields", exact=True)):
                    return fr
            except Exception:
                pass
        page.wait_for_timeout(500)
    raise RuntimeError("Export to Excel dialog not found")


def debug_dump(page, scope, name):
    try:
        page.screenshot(path=str(DEBUG_DIR / f"debug_{name}.png"))
        html = scope.evaluate("() => document.body.outerHTML")
        (DEBUG_DIR / f"debug_{name}.html").write_text(html, encoding="utf-8")
        print(f"   debug saved: debug_{name}.png / .html  (send me these)")
    except Exception:
        pass


def click_outside(page, scope):
    # User-confirmed: clicking outside closes the dropdown.
    for sc in (scope, page):
        t = _vis(sc.get_by_text("Export to Excel", exact=True))
        if t:
            t[0].click()
            page.wait_for_timeout(400)
            return
    _vis(scope.get_by_text("Segment", exact=True))[0].click()
    page.wait_for_timeout(400)


def open_ms(page, scope, label):
    """Open the multiple-select on the same row as label. Returns (parent, drop)."""
    lab = _vis(scope.get_by_text(label, exact=True))
    if not lab:
        raise RuntimeError(f"Label not found: {label}")
    lb = lab[0].bounding_box()
    cy = lb["y"] + lb["height"] / 2

    parent = None
    for el in _vis(scope.locator(".ms-parent")):
        bb = el.bounding_box()
        if bb and abs((bb["y"] + min(bb["height"], 40) / 2) - cy) <= 18:
            parent = el
            break
    if parent is None:
        debug_dump(page, scope, f"no_dropdown_{label}")
        raise RuntimeError(f"Dropdown for '{label}' not found (.ms-parent)")

    parent.locator(".ms-choice").first.click()
    page.wait_for_timeout(500)

    drop = parent.locator(".ms-drop")
    if not (drop.count() and drop.first.is_visible()):
        # some builds attach the drop list to <body>
        drops = _vis(scope.locator(".ms-drop"))
        if not drops:
            debug_dump(page, scope, f"not_opened_{label}")
            raise RuntimeError(f"Dropdown '{label}' did not open")
        return parent, drops[-1]
    return parent, drop.first


def _set_box(page, label_el, want):
    cb = label_el.locator("input[type=checkbox]").first
    if cb.is_checked() != want:
        label_el.click()
        page.wait_for_timeout(250)
    if cb.is_checked() != want:
        cb.evaluate("(e, v) => { if (e.checked !== v) e.click(); }", want)
        page.wait_for_timeout(250)
    return cb.is_checked() == want


def untick_select_all(page, scope, drop, label):
    sa = drop.locator("li.ms-select-all label")
    if not sa.count():
        sa = drop.locator("label").filter(has_text=re.compile(r"Select all", re.I))
    if not sa.count():
        debug_dump(page, scope, f"no_selectall_{label}")
        raise RuntimeError(f"[Select all] not found in {label}")
    if not _set_box(page, sa.first, False):
        raise RuntimeError(f"Could not untick [Select all] in {label}")


def tick_option(page, drop, pattern, name):
    opts = _vis(drop.locator("li:not(.ms-select-all) label").filter(has_text=re.compile(pattern)))
    if not opts:
        raise RuntimeError(f"Option not found: {name}")
    if not _set_box(page, opts[0], True):
        raise RuntimeError(f"Could not tick: {name}")


def set_languages_english(page, scope):
    parent, drop = open_ms(page, scope, "Languages")
    untick_select_all(page, scope, drop, "Languages")
    tick_option(page, drop, r"^\s*English\s*$", "English")
    click_outside(page, scope)


def set_fields(page, scope):
    parent, drop = open_ms(page, scope, "Fields")
    untick_select_all(page, scope, drop, "Fields")
    search = drop.locator(".ms-search input").first
    for code in EXPORT_FIELDS:
        search.click()
        search.fill("")
        search.press_sequentially(code, delay=40)   # keyup triggers filtering
        page.wait_for_timeout(700)
        tick_option(page, drop, r"\(" + re.escape(code) + r"\)", code)
        print(f"   field ticked: {code}")
    search.fill("")
    search.press("Backspace")
    click_outside(page, scope)
    try:
        print("   Fields now:", parent.locator(".ms-choice").first.inner_text().strip())
    except Exception:
        pass


def click_export(page, scope):
    for sc in (scope, page):
        btns = _vis(sc.get_by_role("button", name="Export", exact=True))
        if btns:
            btns[-1].click()
            return
    raise RuntimeError("Export button not found")


def fill_export_dialog(page):
    scope = export_scope(page)
    page.wait_for_timeout(800)
    set_languages_english(page, scope)
    print("8. Languages = English")
    set_fields(page, scope)
    print("9. Fields selected")
    click_export(page, scope)
    print("10. Export clicked")


# ===================== OK -> JOBS -> DOWNLOAD =====================
DOWNLOADS_DIR = Path.home() / "Downloads"
JOB_WAIT_SECONDS = 600   # max wait for the export job to finish


def click_ok(page):
    # "Excel export started. To see progress and result, click Jobs." -> OK
    page.get_by_text(re.compile(r"Excel export started", re.I)).first.wait_for(
        state="visible", timeout=60000)
    ok = page.get_by_role("button", name="OK", exact=True)
    if not _vis(ok):
        ok = page.get_by_text("OK", exact=True)
    _vis(ok)[0].click()
    page.wait_for_timeout(800)


def jobs_panel_open(page):
    return bool(_vis(page.get_by_text("Jobs", exact=True))) and \
           bool(_vis(page.get_by_text(re.compile(r"^\s*Export:"))))


def open_jobs(page):
    # Top-right header icon (briefcase with clock) named "Jobs".
    cands = [
        page.get_by_role("button", name=re.compile(r"^jobs?$", re.I)),
        page.locator('[title="Jobs" i]'),
        page.locator('[aria-label="Jobs" i]'),
        page.locator('[title*="job" i]'),
        page.locator('[aria-label*="job" i]'),
        page.locator('[data-icon-name*="job" i], [data-icon-name*="briefcase" i], [data-icon-name*="suitcase" i]'),
    ]
    for c in cands:
        els = _vis(c)
        if els:
            el = els[0]
            if el.evaluate("e => e.tagName.toLowerCase() === 'svg'"):
                el = el.locator("xpath=..")
            el.click()
            page.wait_for_timeout(1000)
            if jobs_panel_open(page):
                return
    # Fallback: leftmost of the icon group at top-right of header
    vp = page.viewport_size or {"width": 1600, "height": 900}
    icons = []
    for el in _vis(page.locator("button, a, [role=button]")):
        try:
            bb = el.bounding_box()
            if bb and bb["y"] < 70 and bb["x"] > vp["width"] * 0.80 and bb["width"] < 60:
                icons.append((bb["x"], el))
        except Exception:
            pass
    icons.sort(key=lambda t: t[0])
    for _, el in icons[:2]:
        el.click()
        page.wait_for_timeout(1000)
        if jobs_panel_open(page):
            return
        page.keyboard.press("Escape")
    raise RuntimeError("Could not open the Jobs panel")


def _top_job_row(page):
    """First (newest) 'Export: Item' row in the Jobs panel."""
    label = _vis(page.get_by_text(re.compile(r"^\s*Export:")))
    if not label:
        return None
    lab = label[0]
    # Go up until the container holds the row's download/trash icons.
    for depth in range(1, 7):
        row = lab.locator(f"xpath=ancestor::*[{depth}]")
        try:
            if row.locator("svg").count() >= 2:
                return row
        except Exception:
            pass
    return lab.locator("xpath=ancestor::*[3]")


def _download_btn(row):
    for sel in ['[data-icon-name*="download" i]', '[title*="download" i]',
                '[aria-label*="download" i]']:
        loc = row.locator(sel)
        if loc.count() and loc.first.is_visible():
            el = loc.first
            if el.evaluate("e => e.tagName.toLowerCase() === 'svg'"):
                el = el.locator("xpath=..")
            return el
    # Fallback: icon just left of the trash icon (2nd rightmost on bottom line)
    icons = []
    for i in range(row.locator("svg").count()):
        sv = row.locator("svg").nth(i)
        try:
            bb = sv.bounding_box()
            if bb and sv.is_visible():
                icons.append((bb["y"], bb["x"], sv))
        except Exception:
            pass
    if len(icons) < 2:
        return None
    maxy = max(t[0] for t in icons)
    bottom = sorted([t for t in icons if abs(t[0] - maxy) < 8], key=lambda t: t[1])
    if len(bottom) >= 2:
        return bottom[-2][2].locator("xpath=..")
    return None


def _refresh_jobs(page):
    for sel in ['[data-icon-name*="refresh" i]', '[data-icon-name*="sync" i]',
                '[data-icon-name*="rotate" i]', '[title*="refresh" i]']:
        els = _vis(page.locator(sel))
        if els:
            # refresh icon is in the Jobs panel header (rightmost one)
            els.sort(key=lambda e: (e.bounding_box() or {"x": 0})["x"])
            el = els[-1]
            if el.evaluate("e => e.tagName.toLowerCase() === 'svg'"):
                el = el.locator("xpath=..")
            el.click()
            page.wait_for_timeout(1500)
            return
    # fallback: close and reopen panel
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    open_jobs(page)


def download_top_job(page, series):
    end = time.time() + JOB_WAIT_SECONDS
    while time.time() < end:
        row = _top_job_row(page)
        btn = _download_btn(row) if row is not None else None
        if btn is not None:
            try:
                with page.expect_download(timeout=20000) as dl:
                    btn.click()
                return _save_download(dl.value, series)
            except PlaywrightTimeoutError:
                pass
        print("   job still running, refreshing Jobs...")
        _refresh_jobs(page)
        page.wait_for_timeout(3000)
    raise RuntimeError("Export job did not finish in time")


def _save_download(download, series):
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(download.suggested_filename).suffix.lower() or ".xlsx"
    final = DOWNLOADS_DIR / f"{series}_PIM.xlsx"
    if ext == ".zip":
        import zipfile
        tmp = DOWNLOADS_DIR / f"{series}_PIM_tmp.zip"
        download.save_as(tmp)
        with zipfile.ZipFile(tmp) as z:
            xl = [n for n in z.namelist() if n.lower().endswith((".xlsx", ".xls"))]
            if not xl:
                raise RuntimeError("Downloaded zip has no Excel file")
            final = final.with_suffix(Path(xl[0]).suffix)
            final.write_bytes(z.read(xl[0]))
        tmp.unlink(missing_ok=True)
    else:
        final = final.with_suffix(ext)
        if final.exists():
            final.unlink()
        download.save_as(final)
    return final

def run(series):
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=False,
            accept_downloads=True, viewport=None, args=["--start-maximized"]
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(ACTION_TIMEOUT_MS)
        page.goto(INRIVER_URL, wait_until="domcontentloaded")

        print("Log in manually if inRiver asks. Waiting for Dashboard...")
        # Login is the only manual part. Dashboard text is visible in your screenshot.
        page.get_by_text("Dashboard", exact=True).wait_for(
            state="visible", timeout=LOGIN_TIMEOUT_MS
        )

        print("1. Dashboard ready")
        open_query_editor(page)
        print("2. Query Editor opened")
        select_item(page)
        print("3. Entity Type = Item")
        add_series_condition(page)
        print("4. Condition = Series #")
        enter_series(page, series)
        print(f"5. Series value = {series}")
        search(page)
        print("6. Search with these criteria clicked")
        open_export_all(page)
        print("7. Export all selected")
        fill_export_dialog(page)
        click_ok(page)
        print("11. OK clicked")
        open_jobs(page)
        print("12. Jobs opened")
        out = download_top_job(page, series)
        print(f"13. DONE -> saved: {out}")
        ctx.close()



def run_flow(series, log=print):
    """Full flow for the website helper. Returns saved file path."""
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE_DIR), channel="msedge", headless=False,
            accept_downloads=True, viewport=None, args=["--start-maximized"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(ACTION_TIMEOUT_MS)
        try:
            page.goto(INRIVER_URL, wait_until="domcontentloaded")
            log("Waiting for inRiver login (log in if asked)")
            page.get_by_text("Dashboard", exact=True).wait_for(
                state="visible", timeout=LOGIN_TIMEOUT_MS)
            log("Opening Query Editor");       open_query_editor(page)
            log("Entity Type = Item");         select_item(page)
            log("Condition = Series #");       add_series_condition(page)
            log(f"Series value = {series}");   enter_series(page, series)
            log("Searching");                  search(page)
            log("Export all");                 open_export_all(page)
            log("Selecting English + fields"); fill_export_dialog(page)
            log("Confirming export");          click_ok(page)
            log("Opening Jobs");               open_jobs(page)
            log("Waiting for job and downloading")
            return download_top_job(page, series)
        finally:
            ctx.close()

if __name__ == "__main__":
    series = (sys.argv[1] if len(sys.argv) > 1 else input("Series # (example B1010): ")).strip().upper()
    if not series:
        raise SystemExit("Series # is required")
    if INRIVER_URL.startswith("PASTE_"):
        raise SystemExit("Set INRIVER_URL at the top of this file first.")
    run(series)
