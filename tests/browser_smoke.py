"""Optional Playwright end-to-end test. Requires Chromium. All inputs are local."""

import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/skill-to-graph/scripts/skill_to_graph.py"
DEMO = ROOT / "examples/release-notes"


def render(target, page, *opts):
    subprocess.run([sys.executable, str(CLI), str(target), "-o", str(page), *opts], check=True)


def smoke(browser, work):
    out = work / "graph.html"
    render(DEMO, out, "--graph", str(DEMO.with_suffix(".graph.json")))
    page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    errors = []
    requests = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "request", lambda req: requests.append(req.url) if not req.url.startswith("file:") else None
    )
    page.set_default_timeout(3500)
    page.goto(out.as_uri())
    page.wait_for_selector("#stage .card")
    get = page.locator

    def action(name):
        get(f'[data-action="{name}"]').first.click()

    def selected(key):
        assert get(".card.selected").get_attribute("data-id") == key
        assert get("#right h2").text_content()

    selected("breaking")
    get('[data-id="breaking"]').hover()
    assert get(".edge.hot").count() == 3
    assert get(".card.dim").count() == 3
    get('[data-expand="sort"]').click()
    selected("read")
    assert get(".card").count() == 9
    assert get('[data-a="history"][data-b="read"]').count() == 1
    assert get('[data-a="group"][data-b="breaking"]').count() == 1
    action("collapse")
    selected("sort")
    get('[data-id="sort"]').dblclick()
    selected("read")
    get('[data-id="flag"]').click()
    selected("flag")
    get(".snippet button").click()
    assert get("dialog .marked").first.inner_text().startswith("21")
    get(".marked button").first.click()
    selected("flag")
    action("collapse")
    page.keyboard.press("/")
    get("#search").fill("Read records")
    page.keyboard.press("Enter")
    selected("read")
    get("#search").fill("")
    action("path")
    get('[data-action="scenario"][data-key="1"]').click()
    selected("history")
    assert get(".card.traced").count() == 6
    for k in ["sort", "breaking", "highlight"]:
        action("forward")
        selected(k)
    page.keyboard.press("ArrowLeft")
    selected("breaking")
    action("clear")
    assert get(".card.traced").count() == 0
    get('[data-key="architecture"]').first.click()
    assert get(".card").count() == 3
    get('[data-key="overview"]').first.click()
    assert get(".card").count() >= 5
    get('[data-key="workflow"]').first.click()
    action("lang")
    assert get("nav [aria-pressed=true]").inner_text() == "执行逻辑"
    action("files")
    get("#find-file").fill("writing")
    get(".file-list button:visible").click()
    assert "writing.md" in get(".filename").inner_text()
    page.keyboard.press("Escape")
    action("fit")
    before = get("#zoom").inner_text()
    action("plus")
    assert get("#zoom").inner_text() != before
    scene = get("#scene")
    old = scene.get_attribute("transform")
    page.mouse.move(340, 420)
    page.mouse.down()
    page.mouse.move(380, 470, steps=4)
    page.mouse.up()
    assert scene.get_attribute("transform") != old
    action("fit")
    for key in ["json", "svg", "mermaid"]:
        action("export")
        with page.expect_download() as event:
            get(f'#menu [data-key="{key}"]').click()
        data = event.value.path().read_bytes()
        if key == "svg":
            assert ET.fromstring(data).tag.endswith("svg")
            assert b"Commit history" in data
        elif key == "json":
            assert len(json.loads(data)["views"]) == 3
        else:
            assert b"flowchart TD" in data and b"Breaking change?" in data
    page.set_viewport_size({"width": 390, "height": 844})
    get("#right").wait_for(state="hidden")
    get('[data-id="verify"]').click()
    selected("verify")
    get("#right").wait_for(state="visible")
    get("#right [data-action=right]").click()
    action("left")
    get("#left").wait_for(state="visible")
    get("#outline [data-key=history]").click()
    selected("history")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    # Text in source files must not become a script or element in the reader.
    hostile = work / "sample"
    hostile.mkdir()
    (hostile / "SKILL.md").write_text(
        '# Hello </title>\n## </script><img src="x" onerror="window.hacked=1">\n', encoding="utf-8"
    )
    safe = work / "safe.html"
    render(hostile, safe)
    page.set_viewport_size({"width": 1280, "height": 800})
    page.goto(safe.as_uri())
    page.wait_for_selector(".card")
    action("files")
    assert not page.evaluate("Boolean(window.hacked || document.querySelector('img'))")
    assert not requests, requests
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        instance = pw.chromium.launch()
        smoke(instance, Path(tmp))
        instance.close()
    print("Browser smoke test passed.")
