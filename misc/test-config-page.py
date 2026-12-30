#!/usr/bin/env python3
"""Drive webconfig/config.htm in a headless browser and check the controls that carry
their own logic - the ones a rendered page cannot be eyeballed for.

Runs against the shipped self-extracting artifact, not the unpacked source, so it also
proves the page survives being packed. Nothing pairs over WebHID from a build machine,
so the page is put into its connected state by hand and values are pushed in the way an
incoming report would.

Setup, from misc/:

    python3 -m venv venv
    ./venv/bin/pip install -r requirements.txt
    ./venv/bin/playwright install chromium

Usage: misc/venv/bin/python misc/test-config-page.py  (after `make` in webconfig/)
"""
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=Path(__file__).parent,
                           capture_output=True, text=True, check=True).stdout.strip())

fails = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{'' if ok else '  <- ' + str(detail)}")
    if not ok:
        fails.append(name)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_context(viewport={"width": 1140, "height": 1200}).new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto((REPO / "webconfig/config.htm").as_uri())
    # Unpacking is asynchronous: wait for the written document to finish loading, so its
    # load handler has run, and not just for an element of it to exist.
    page.wait_for_function("document.readyState === 'complete' && document.getElementById('panel')",
                           timeout=15000)
    page.evaluate("() => setConnected(true)")

    check("page loads without errors", not errors, errors)

    # ---- status LED --------------------------------------------------------
    check("LED group is present", page.locator("#led-note").count() == 1)
    page.evaluate("() => setValue(document.querySelector('[data-key=\"88\"]'), 0)")
    check("seconds field is disabled while the LED is always on",
          page.eval_on_selector('.led-part input.sec', "e => e.disabled"))

    def timers_on():
        return page.evaluate('''() => [...document.querySelectorAll('.led-part')]
            .filter(p => !p.querySelector('input').disabled).map(p => p.dataset.led)''')

    page.evaluate("() => setValue(document.querySelector('[data-key=\"88\"]'), 1)")
    check("when idle brings up the idle timer alone", timers_on() == ["idle"], timers_on())

    page.evaluate("() => setValue(document.querySelector('[data-key=\"88\"]'), 2)")
    check("after switching brings up the switch timer alone", timers_on() == ["switch"], timers_on())

    page.evaluate("() => setValue(document.querySelector('[data-key=\"88\"]'), 3)")
    check("idle + switch brings up both", timers_on() == ["idle", "switch"], timers_on())

    for mode, words in ((4, "only blinks"), (5, "never lights")):
        page.evaluate("mode => setValue(document.querySelector('[data-key=\"88\"]'), mode)", mode)
        note = page.text_content("#led-note")
        check(f"LED mode {mode} has no timer and its own note", timers_on() == [] and words in note,
              [timers_on(), note])
    page.evaluate("() => setValue(document.querySelector('[data-key=\"88\"]'), 3)")

    idle, switch = '[data-led="idle"] input.sec', '[data-led="switch"] input.sec'

    page.evaluate("() => setValue(document.querySelector('[data-key=\"89\"]'), 45)")
    page.evaluate("() => setValue(document.querySelector('[data-key=\"103\"]'), 8)")
    check("both timers render 1:1 as seconds",
          [page.eval_on_selector(idle, "e => e.value"), page.eval_on_selector(switch, "e => e.value")]
          == ["45", "8"],
          [page.eval_on_selector(idle, "e => e.value"), page.eval_on_selector(switch, "e => e.value")])

    page.fill(idle, '90')
    page.dispatch_event(idle, 'change')
    page.fill(switch, '5')
    page.dispatch_event(switch, 'change')
    check("typing seconds writes seconds to the field it belongs to",
          [page.eval_on_selector('[data-key="89"]', "e => e.value"),
           page.eval_on_selector('[data-key="103"]', "e => e.value")] == ["90", "5"],
          [page.eval_on_selector('[data-key="89"]', "e => e.value"),
           page.eval_on_selector('[data-key="103"]', "e => e.value")])

    # ---- screensaver seconds still scale by a million ----------------------
    # The timers follow the keep-awake mode, so give output A one first.
    page.evaluate("() => setValue(document.querySelector('[data-key=\"19\"]'), 1)")
    page.evaluate("() => setValue(document.querySelector('[data-key=\"21\"]'), 300000000)")
    check("screensaver idle still renders as seconds",
          page.eval_on_selector('[data-for="k21"]', "e => e.value") == "300",
          page.eval_on_selector('[data-for="k21"]', "e => e.value"))

    page.fill('[data-for="k21"]', '120')
    page.dispatch_event('[data-for="k21"]', 'change')
    check("screensaver idle still writes microseconds",
          page.eval_on_selector('[data-key="21"]', "e => e.value") == "120000000",
          page.eval_on_selector('[data-key="21"]', "e => e.value"))

    # ---- uniform speed -----------------------------------------------------
    # Off, Speed X and Y decide and the resolution pickers and pointer speed are dimmed; on,
    # the other way round. The pickers sit on the screens in the diagram, numbered left to
    # right, while the firmware counts screens out from the border, so each has to set the
    # right pair of keys: A's screens are 30-35 and B's 60-65, width then height.
    def uniform_state():
        return page.evaluate("""() => ({
            pickers: [...document.querySelectorAll('.res-pre')].every(p => p.disabled),
            speed: el('k107').disabled,
            speedx: document.querySelector('.api[data-n="spx"]').disabled,
            note: document.querySelector('.spd-note').hidden,
        })""")

    def pickers(output):
        return page.evaluate("""o => [...document.querySelectorAll(`.res-pre[data-o="${o}"]`)]
            .filter(p => !p.closest('.mon').hidden).map(p => [p.dataset.s, p.value])""", output)

    def values(*keys):
        return [page.eval_on_selector(f"#k{key}", "e => e.value") for key in keys]

    page.evaluate("() => setValue(el('k106'), 0)")
    check("off, the pickers and the pointer speed are dimmed and Speed X is not",
          uniform_state() == {"pickers": True, "speed": True, "speedx": False, "note": True},
          uniform_state())

    page.click('.sw[data-for="k106"]')
    check("the switch turns it on", page.eval_on_selector("#k106", "e => e.checked"))
    check("which hands the speed over from Speed X and Y",
          uniform_state() == {"pickers": False, "speed": False, "speedx": True, "note": False},
          uniform_state())

    page.evaluate("() => setValue(el('k107'), 150)")
    check("the pointer speed reads as a percentage",
          page.eval_on_selector('.val[data-for="k107"]', "e => e.textContent") == "150%",
          page.eval_on_selector('.val[data-for="k107"]', "e => e.textContent"))

    # B on the left with two screens, the desk this was asked for: the screen drawn on the
    # right, next to the border, is the firmware's first.
    page.evaluate("""() => {
        setValue(el('k47'), 1); setValue(el('k41'), 2);
        setValue(el('k60'), 2560); setValue(el('k61'), 1440);
        setValue(el('k62'), 1920); setValue(el('k63'), 1080);
    }""")
    check("on a left output the screen drawn next to the border is the firmware's first",
          pickers("B") == [["2", "1920x1080"], ["1", "2560x1440"]], pickers("B"))

    page.evaluate("""() => {
        setValue(el('k17'), 2); setValue(el('k11'), 3);
        setValue(el('k30'), 2560); setValue(el('k31'), 1440);
        setValue(el('k32'), 3840); setValue(el('k33'), 2160);
        setValue(el('k34'), 1920); setValue(el('k35'), 1080);
    }""")
    check("on a right output they run out from the border as drawn",
          pickers("A") == [["1", "2560x1440"], ["2", "3840x2160"], ["3", "1920x1080"]],
          pickers("A"))

    page.select_option('.res-pre[data-o="B"][data-mon="0"]', "3440x1440")
    check("a preset picked on a screen fills in that screen's pair",
          values(62, 63) == ["3440", "1440"], values(62, 63))
    check("and leaves the other screen alone", values(60, 61) == ["2560", "1440"], values(60, 61))

    row = page.locator('.res-row[data-o="B"][data-s="1"]')
    check("no row to type into while every screen is on a preset",
          page.locator('.res-row[data-o="B"]:not([hidden])').count() == 0)
    page.select_option('.res-pre[data-o="B"][data-mon="1"]', "custom")
    check("Custom opens one for that screen", row.is_visible())
    check("named by its number in the diagram", row.locator(".res-n").text_content() == "2",
          row.locator(".res-n").text_content())

    page.fill("#k60", "3000")
    page.dispatch_event("#k60", "change")
    page.fill("#k61", "2000")
    page.dispatch_event("#k61", "change")
    check("what is typed there is the resolution", values(60, 61) == ["3000", "2000"],
          values(60, 61))
    check("and the picker stays on Custom, which no preset has",
          page.eval_on_selector('.res-pre[data-o="B"][data-mon="1"]', "e => e.value") == "custom")

    page.fill("#k61", "10")
    page.dispatch_event("#k61", "change")
    check("too small a number is raised to the least the board takes",
          values(61) == ["64"], values(61))
    page.fill("#k61", "")
    page.dispatch_event("#k61", "change")
    check("and an emptied box goes back to what the board holds", values(61) == ["1440"],
          values(61))

    page.select_option('.res-pre[data-o="B"][data-mon="1"]', "2560x1440")
    check("picking a preset closes the row again", not row.is_visible())

    page.evaluate("() => setValue(el('k41'), 1)")
    check("one picker for one screen", len(pickers("B")) == 1, pickers("B"))

    page.click('.sw[data-for="k106"]')
    check("and off dims them again", uniform_state()["pickers"], uniform_state())

    # ---- shortcuts ---------------------------------------------------------
    rows = page.locator(".hk-row")
    check("one row per hotkey", rows.count() == 12, rows.count())

    first = page.locator('.hk[data-for="k90"]')
    check("an unset shortcut shows the compiled-in default",
          first.text_content() == "Left Ctrl + Caps Lock", first.text_content())
    check("its Default button is disabled while nothing is stored",
          page.eval_on_selector('.hk-x[data-for="k90"]', "e => e.disabled"))

    align = page.locator('.hk[data-for="k99"]')
    check("a two-key default reads back whole",
          align.text_content() == "Right Shift + F12 + Y", align.text_content())

    slow = page.locator('.hk[data-for="k91"]')
    # Listed in bit order, which is not the order src/keyboard.c happens to write them.
    check("a modifier-only default reads back whole",
          slow.text_content() == "Right Ctrl + Right Alt", slow.text_content())

    # Record Left Ctrl + F5 into the switch shortcut.
    first.click()
    check("clicking a shortcut starts recording", "hk-cap" in (first.get_attribute("class") or ""))
    page.keyboard.down("Control")
    page.keyboard.down("F5")
    page.keyboard.up("F5")
    page.keyboard.up("Control")

    packed = page.eval_on_selector('[data-key="90"]', "e => e.value")
    check("the combination is stored packed", packed == str(0x01 | (0x3e << 8)), packed)
    check("and shown back", first.text_content() == "Left Ctrl + F5", first.text_content())
    check("recording stops", "hk-cap" not in (first.get_attribute("class") or ""))
    check("the row now reads as set", "hk-set" in (first.get_attribute("class") or ""))
    check("Default is offered once something is stored",
          not page.eval_on_selector('.hk-x[data-for="k90"]', "e => e.disabled"))

    check("config mode is listed but not settable",
          page.locator('.hk-fix').count() == 1
          and page.locator('.hk-fix').text_content() == "Left Ctrl + Right Shift + C + O",
          page.locator('.hk-fix').text_content())
    check("and carries no field to send it with",
          page.locator('[data-key="100"]').count() == 0)

    # Two keys, and Escape backing out.
    cfg = page.locator('.hk[data-for="k99"]')
    cfg.click()
    page.keyboard.down("Shift")
    page.keyboard.down("KeyQ")
    page.keyboard.down("KeyW")
    page.keyboard.up("KeyW")
    page.keyboard.up("KeyQ")
    page.keyboard.up("Shift")
    check("two keys and a modifier are recorded",
          page.eval_on_selector('[data-key="99"]', "e => e.value")
          == str(0x02 | (0x14 << 8) | (0x1a << 16)),
          page.eval_on_selector('[data-key="99"]', "e => e.value"))

    lock = page.locator('.hk[data-for="k92"]')
    before = page.eval_on_selector('[data-key="92"]', "e => e.value")
    lock.click()
    page.keyboard.press("Escape")
    check("Escape leaves the shortcut alone",
          page.eval_on_selector('[data-key="92"]', "e => e.value") == before)
    check("and puts the label back", lock.text_content() == "Right Ctrl + K", lock.text_content())

    # Pick: the fallback for combinations the browser keeps to itself, which the recorder
    # can never hear. Ctrl+Shift+Tab is one of them.
    page.click('.hk-p[data-hk="k92"]')
    check("Pick opens the editor on that shortcut",
          page.eval_on_selector('#hk-ed-t', "e => e.textContent") == "Lock switching",
          page.eval_on_selector('#hk-ed-t', "e => e.textContent"))

    prefill = '''() => [[...document.querySelectorAll('#hk-mods button')]
        .filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.dataset.m),
        el('hk-k1').value, el('hk-k2').value]'''
    check("prefilled from the combination the row is showing",
          page.evaluate(prefill) == [["16"], "14", "0"], page.evaluate(prefill))

    page.click('#hk-mods button[data-m="16"]')   # drop Right Ctrl
    page.click('#hk-mods button[data-m="1"]')    # Left Ctrl
    page.click('#hk-mods button[data-m="2"]')    # Left Shift
    page.select_option('#hk-k1', '43')           # Tab
    page.select_option('#hk-k2', '0')
    page.click('#hk-ed-set')
    check("a combination the browser eats can still be set by hand",
          page.eval_on_selector('[data-key="92"]', "e => e.value") == str(0x01 | 0x02 | (0x2b << 8)),
          page.eval_on_selector('[data-key="92"]', "e => e.value"))
    check("and reads back as itself",
          page.locator('.hk[data-for="k92"]').text_content() == "Left Ctrl + Left Shift + Tab",
          page.locator('.hk[data-for="k92"]').text_content())
    check("the editor closes once it is set", page.eval_on_selector('#hk-ed', "e => e.hidden"))

    page.click('.hk-p[data-hk="k92"]')
    page.click('#hk-mods button[data-m="128"]')
    page.click('#hk-ed-cancel')
    check("Cancel leaves the shortcut as it was",
          page.eval_on_selector('[data-key="92"]', "e => e.value") == str(0x01 | 0x02 | (0x2b << 8)))

    page.click('.hk-x[data-for="k90"]')
    check("Default clears what was stored",
          page.eval_on_selector('[data-key="90"]', "e => e.value") == "0")
    check("and the label goes back to the compiled-in one",
          first.text_content() == "Left Ctrl + Caps Lock", first.text_content())

    # ---- combinations the page will not store ------------------------------
    # Modifiers with no key match every report that merely holds them, so the entry would
    # answer for everything below it - src/keyboard.c clears one on sight either way.
    before = page.eval_on_selector('[data-key="92"]', "e => e.value")
    lock.click()
    page.keyboard.down("Control")
    page.keyboard.up("Control")
    check("a modifier on its own is not stored",
          page.eval_on_selector('[data-key="92"]', "e => e.value") == before,
          page.eval_on_selector('[data-key="92"]', "e => e.value"))
    check("and the row says why",
          "needs a key" in page.eval_on_selector('#hk-m', "e => e.textContent"),
          page.eval_on_selector('#hk-m', "e => e.textContent"))

    # The same rule under Pick, which builds the value its own way.
    page.click('.hk-p[data-hk="k92"]')
    page.select_option('#hk-k1', '0')
    page.select_option('#hk-k2', '0')
    page.click('#hk-mods button[data-m="8"]')
    page.click('#hk-ed-set')
    check("Pick refuses a modifier-only combination too",
          page.eval_on_selector('[data-key="92"]', "e => e.value") == before)
    check("and stays open so it can be corrected",
          not page.eval_on_selector('#hk-ed', "e => e.hidden"))
    page.click('#hk-ed-cancel')

    # Two entries on one combination leaves the lower of them dead. Set through Pick, so
    # that which Ctrl and which Shift is not left to the browser.
    page.click('.hk-p[data-hk="k92"]')
    page.click('#hk-mods button[data-m="1"]')    # drop Left Ctrl
    page.click('#hk-mods button[data-m="2"]')    # drop Left Shift
    page.click('#hk-mods button[data-m="16"]')   # Right Ctrl
    page.select_option('#hk-k1', '15')           # L, which is Lock both screens
    page.select_option('#hk-k2', '0')
    page.click('#hk-ed-set')
    check("a combination another shortcut already has is not stored",
          page.eval_on_selector('[data-key="92"]', "e => e.value") == before,
          page.eval_on_selector('[data-key="92"]', "e => e.value"))
    check("and the row names the one that has it",
          "Lock both screens" in page.eval_on_selector('#hk-m', "e => e.textContent"),
          page.eval_on_selector('#hk-m', "e => e.textContent"))

    # Config mode is in that search too, though it has no field of its own.
    page.select_option('#hk-k1', '6')            # C
    page.select_option('#hk-k2', '18')           # O
    page.click('#hk-mods button[data-m="16"]')   # drop Right Ctrl
    page.click('#hk-mods button[data-m="1"]')    # Left Ctrl
    page.click('#hk-mods button[data-m="32"]')   # Right Shift
    page.click('#hk-ed-set')
    check("nor may one take the combination that reaches this page",
          page.eval_on_selector('[data-key="92"]', "e => e.value") == before,
          page.eval_on_selector('[data-key="92"]', "e => e.value"))
    check("and that row is named as well",
          "Config mode" in page.eval_on_selector('#hk-m', "e => e.textContent"),
          page.eval_on_selector('#hk-m', "e => e.textContent"))
    page.click('#hk-ed-cancel')

    # Slow mouse is built without a key, so modifiers alone are what it is for.
    slow.click()
    page.keyboard.down("Control")
    page.keyboard.down("Alt")
    page.keyboard.up("Alt")
    page.keyboard.up("Control")
    check("the one shortcut built without a key may still be set to modifiers alone",
          page.eval_on_selector('[data-key="91"]', "e => e.value") == str(0x01 | 0x04),
          page.eval_on_selector('[data-key="91"]', "e => e.value"))
    check("and a combination that is accepted clears the note",
          page.eval_on_selector('#hk-m', "e => e.textContent") == "",
          page.eval_on_selector('#hk-m', "e => e.textContent"))

    # ---- turning one off ---------------------------------------------------
    # A shortcut that answers is swallowed on the way, so the only way to get the key back
    # is to have the entry answer nothing at all. HOTKEY_OFF in src/include/keyboard.h.
    HOTKEY_OFF = 0xff000000

    gaming = page.locator('.hk[data-for="k94"]')
    page.click('.hk-o[data-for="k94"]')
    check("Off stores the value that stands for it",
          page.eval_on_selector('[data-key="94"]', "e => e.value") == str(HOTKEY_OFF),
          page.eval_on_selector('[data-key="94"]', "e => e.value"))
    check("and the row says so rather than naming a combination",
          gaming.text_content() == "Disabled", gaming.text_content())
    check("the row does not read as one set to a combination",
          "hk-set" not in (gaming.get_attribute("class") or ""),
          gaming.get_attribute("class"))
    check("Off has nothing left to offer once it is off",
          page.eval_on_selector('.hk-o[data-for="k94"]', "e => e.disabled"))
    check("and Default is what is left to press",
          not page.eval_on_selector('.hk-x[data-for="k94"]', "e => e.disabled"))

    # Pick has no combination to open on, so it offers the compiled-in one.
    page.click('.hk-p[data-hk="k94"]')
    check("Pick on a row that is off opens on the compiled-in combination",
          page.evaluate(prefill) == [["1", "32"], "10", "0"], page.evaluate(prefill))
    page.click('#hk-ed-cancel')

    # What it was holding is nobody's now, so another row may take it. Keep awake: pong is
    # built on the same two modifiers, so only the key has to change.
    page.click('.hk-p[data-hk="k95"]')
    page.select_option('#hk-k1', '10')           # G, which Gaming mode was built with
    page.select_option('#hk-k2', '0')
    page.click('#hk-ed-set')
    check("a combination freed by a row that is off can be taken",
          page.eval_on_selector('[data-key="95"]', "e => e.value")
          == str(0x01 | 0x20 | (0x0a << 8)),
          page.eval_on_selector('#hk-m', "e => e.textContent"))

    page.click('.hk-x[data-for="k94"]')
    check("Default turns it back on",
          page.eval_on_selector('[data-key="94"]', "e => e.value") == "0")
    check("and the compiled-in combination is back on the row",
          gaming.text_content() == "Left Ctrl + Right Shift + G", gaming.text_content())
    check("Off is offered again", not page.eval_on_selector('.hk-o[data-for="k94"]', "e => e.disabled"))

    # Recording over a row that is off is the other way back on.
    page.click('.hk-o[data-for="k95"]')
    slowoff = page.locator('.hk[data-for="k95"]')
    check("a second row can be turned off too", slowoff.text_content() == "Disabled",
          slowoff.text_content())
    slowoff.click()
    page.keyboard.down("Control")
    page.keyboard.down("F7")
    page.keyboard.up("F7")
    page.keyboard.up("Control")
    check("recording a combination turns it back on",
          page.eval_on_selector('[data-key="95"]', "e => e.value") == str(0x01 | (0x40 << 8)),
          page.eval_on_selector('[data-key="95"]', "e => e.value"))

    check("config mode has no way to be turned off",
          page.locator('.hk-o[data-for="k100"]').count() == 0
          and page.locator('.hk-o').count() == 11,
          page.locator('.hk-o').count())

    # ---- nothing reaches the device before Save ----------------------------
    # Every control used to push its value the moment it changed, so a shortcut was live
    # on the device while the page still read "Unsaved changes" - handle_api_msgs writes
    # the combination into the running config and calls hotkeys_apply_config on the spot.
    # A stand-in for the device records what actually goes out.
    page.evaluate("""() => {
        window.__sent = [];
        device = {opened: true,
                  sendReport: (id, bytes) => { window.__sent.push([...bytes]);
                                               return Promise.resolve(); }};
        markClean();
    }""")

    quiet = page.locator('.hk[data-for="k90"]')
    quiet.click()
    page.keyboard.down("Alt")
    page.keyboard.down("F9")
    page.keyboard.up("F9")
    page.keyboard.up("Alt")
    combo = 0x04 | (0x42 << 8)          # Left Alt + F9

    # A proxy control that is not a shortcut, since they all went through the same push.
    page.evaluate("""() => {
        const seg = document.querySelector('.seg[data-for]');
        const input = el(seg.dataset.for);
        window.__seg = input.dataset.key;
        [...seg.querySelectorAll('button')]
            .find(b => b.dataset.v !== String(input.value)).click();
    }""")

    check("the shortcut is recorded on the page",
          page.eval_on_selector('[data-key="90"]', "e => e.value") == str(combo),
          page.eval_on_selector('[data-key="90"]', "e => e.value"))
    check("but nothing is sent to the device", page.evaluate("() => __sent.length") == 0,
          page.evaluate("() => __sent"))
    check("and the page knows it is holding changes", page.evaluate("() => dirty") is True)

    page.evaluate("async () => { await saveHandler(); }")

    # Direct reports are 0xaa 0x55 <type> <payload>; the proxy copy that goes to the other
    # board carries the type in data[0] instead, and is the same value either way.
    sent = page.evaluate("() => __sent")
    values = {b[3]: int.from_bytes(bytes(b[4:8]), "little")
              for b in sent if b[2] == 21}

    check("Save is what writes the shortcut", values.get(90) == combo, values.get(90))
    check("and every other edit with it",
          int(page.evaluate("() => __seg")) in values, sorted(values))
    check("with the store-to-flash message last",
          [b[2] for b in sent if b[2] in (18, 21)][-1] == 18,
          [b[2] for b in sent])
    check("and the page is clean again", page.evaluate("() => dirty") is False)

    # Off reaches the device as the value the firmware reads for it. A row that arrives off
    # goes back out on the next Save, which writes every setting, so it has to go out as
    # the same Off: the sentinel has its top bit set, and a page that composed it as a
    # signed number would still have to pack it to the same four bytes.
    page.evaluate("() => { __sent = []; markClean(); }")
    page.click('.hk-o[data-for="k96"]')
    page.evaluate("async () => { await saveHandler(); }")
    off_sent = {b[3]: int.from_bytes(bytes(b[4:8]), "little")
                for b in page.evaluate("() => __sent") if b[2] == 21}
    check("Off is what reaches the device", off_sent.get(96) == HOTKEY_OFF, off_sent.get(96))

    page.evaluate("() => { __sent = []; "
                  "setValue(document.querySelector('[data-key=\"96\"]'), 4278190080); "
                  "markClean(); }")
    check("a row that arrives off from the device draws as off",
          page.locator('.hk[data-for="k96"]').text_content() == "Disabled",
          page.locator('.hk[data-for="k96"]').text_content())
    page.evaluate("async () => { await saveHandler(); }")
    again = {b[3]: int.from_bytes(bytes(b[4:8]), "little")
             for b in page.evaluate("() => __sent") if b[2] == 21}
    check("and Save writes it back as the same Off", again.get(96) == HOTKEY_OFF, again.get(96))

    # ---- Save reads back what the board kept -------------------------------
    # The board checks the shortcuts as a set when it stores them and clears one it refuses,
    # which puts that row back on its default. The page runs the same checks before it stores
    # anything, so it takes an Import to get one past them: applyImported writes the field
    # directly.
    def device_says(key, value):
        # One answer to the read Save asks for, the way handleInputReport receives it:
        # 0xaa 0x55 <type> <key> <value, little-endian> ...
        page.evaluate("""([key, value]) => {
            const bytes = new Uint8Array(12);
            bytes.set([0xaa, 0x55, 20, key]);
            new DataView(bytes.buffer).setUint32(4, value, true);
            handleInputReport({data: new DataView(bytes.buffer)});
        }""", [key, value])

    def shortcut_fields():
        fields = page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('.hk[data-for]')]
            .map(v => [el(v.dataset.for).dataset.key, Number(el(v.dataset.for).value)]))""")
        return {int(key): value for key, value in fields.items()}

    lock_both = 0x10 | (0x0f << 8)      # Right Ctrl + L, which Lock both screens is built with
    page.evaluate("v => { __sent = []; markClean(); applyImported(el('k92'), v); }", lock_both)
    page.evaluate("async () => { await saveHandler(); }")
    order = [b[2] for b in page.evaluate("() => __sent")]
    check("Save reads the board back once it has stored it", order[-2:] == [18, 22], order[-3:])

    sent = shortcut_fields()
    device_says(92, 0)                  # refused, and cleared back to the default
    device_says(93, sent[93])           # kept
    note = page.eval_on_selector('#hk-m', "e => e.textContent")
    check("a shortcut the board refused is named", "Lock switching" in note, note)
    check("one it kept is not", "Lock both screens" not in note, note)
    check("and the row shows what the board holds",
          page.locator('.hk[data-for="k92"]').text_content() == "Right Ctrl + K",
          page.locator('.hk[data-for="k92"]').text_content())
    check("which leaves the page clean, since it matches the board again",
          page.evaluate("() => dirty") is False)

    for key, value in sent.items():
        if key not in (92, 93):
            device_says(key, value)
    check("the comparison ends once every shortcut has answered",
          page.evaluate("() => afterSave === null"))

    page.evaluate("async () => { el('hk-m').textContent = ''; await reloadFromDevice(); }")
    device_says(92, 0x01 | (0x05 << 8))
    check("and a read that is not after a Save names nothing",
          page.eval_on_selector('#hk-m', "e => e.textContent") == "",
          page.eval_on_selector('#hk-m', "e => e.textContent"))

    # Config mode's own combination, which the board refuses on every row.
    config_combo = 0x01 | 0x20 | (0x06 << 8) | (0x12 << 16)
    page.evaluate("v => { applyImported(el('k92'), v); applyImported(el('k93'), v); }", config_combo)
    page.evaluate("async () => { await saveHandler(); }")
    device_says(92, 0)
    device_says(93, 0)
    note = page.eval_on_selector('#hk-m', "e => e.textContent")
    check("two refused are named together",
          "Lock switching and Lock both screens" in note and "those rows" in note, note)

    # ---- config mode's five minutes, and a wipe -----------------------------
    # Report bytes: aa 55, then the packet type, then its data.
    page.evaluate('''() => { window.sent = []; lastKept = 0;
        device = {opened: true, sendReport: async (id, r) => { window.sent.push([...r]); }}; }''')
    page.evaluate("() => { for (let v = 20; v < 40; v++) applyImported(el('k12'), v); }")
    sent = page.evaluate("() => window.sent")
    check("a run of edits asks the board for one value, so that it stays in config mode",
          [r[2:4] for r in sent] == [[20, 78]], sent)

    page.evaluate("async () => { window.sent = []; await wipeConfigHandler(); }")
    sent = page.evaluate("() => window.sent")
    check("Wipe Config reads the board back, so the next Save does not undo it",
          [r[2] for r in sent] == [23, 10, 22] and page.evaluate("() => !dirty"), sent)

    page.evaluate("() => { device = undefined; setConnected(true); }")

    # ---- export carries the new fields -------------------------------------
    keys = page.evaluate("() => [...backupFields()].map(e => e.dataset.key)")
    missing = [k for k in ["88", "89", "90", "96", "102", "103"] if k not in keys]
    check("export covers the new settings", not missing, missing)

    check("no errors raised while driving it", not errors, errors)
    browser.close()

print("\n" + ("FAILURES: " + ", ".join(fails) if fails else "ALL PASS"))
sys.exit(1 if fails else 0)
