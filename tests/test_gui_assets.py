"""Every local file the GUI page points at must exist (a missing three.js or font file once left the 3D view dead)."""
import re
from pathlib import Path

GUI = Path(__file__).resolve().parents[1] / "gui"


def refs(text, pattern):
    return [m for m in re.findall(pattern, text) if not m.startswith(("http:", "https:", "data:", "#", "//"))]


def test_index_html_local_scripts_and_styles_exist():
    html = (GUI / "index.html").read_text(encoding="utf-8")
    found = refs(html, r'(?:src|href)="([^"]+)"')
    assert "js/vendor/three.min.js" in found and "js/app.js" in found
    assert [f for f in found if not (GUI / f).is_file()] == []


def test_css_font_files_exist():
    css = (GUI / "css" / "app.css").read_text(encoding="utf-8")
    urls = refs(css, r'url\("?([^")]+)"?\)')
    assert urls, "expected @font-face rules"
    assert [u for u in urls if not (GUI / "css" / u).resolve().is_file()] == []


def test_every_js_import_exists():
    missing = []
    for f in (GUI / "js").rglob("*.js"):
        if "vendor" in f.parts:
            continue
        for imp in re.findall(r'from\s+"(\.[^"]+)"', f.read_text(encoding="utf-8")):
            if not (f.parent / imp).resolve().is_file():
                missing.append(f"{f.name}: {imp}")
    assert missing == []


def test_vendored_libraries_are_the_expected_versions():
    three = (GUI / "js/vendor/three.min.js").read_text(encoding="utf-8", errors="ignore")
    assert "REVISION" in three and '"128"' in three
    assert "THREE.OrbitControls" in (GUI / "js/vendor/OrbitControls.js").read_text(encoding="utf-8")
    assert (GUI / "js/vendor/LICENSE-three.txt").is_file()
