"""The GitHub Pages build (scripts/build_site.py) produces a site that can load the app."""

import importlib.util
import json
import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_site", REPO_ROOT / "scripts" / "build_site.py")
build_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_site)


def test_requirements_skip_streamlit_and_pytest():
    reqs = build_site.runtime_requirements()
    assert "streamlit" not in reqs and "pytest" not in reqs
    assert {"pandas", "numpy", "plotly", "pyyaml"} <= set(reqs)


def test_build_writes_every_file_the_app_needs(tmp_path):
    out = tmp_path / "site"
    build_site.main(["--base-path", "WaitWatch-NI", "--out", str(out)])

    manifest = json.loads((out / "files.json").read_text(encoding="utf-8"))
    assert manifest["entrypoint"] in manifest["files"]
    assert "config/settings.yaml" in manifest["files"]
    for rel in manifest["files"]:
        assert (out / rel).is_file(), rel

    for page in ("index.html", "404.html"):
        html = (out / page).read_text(encoding="utf-8")
        assert 'const BASE = "/WaitWatch-NI/"' in html
        assert "__BASE_PATH__" not in html


def test_live_demo_uses_the_same_theme_as_the_local_app():
    # stlite doesn't read .streamlit/config.toml, so site/index.html repeats the theme.
    # The two copies must agree, or the live demo and `streamlit run` look different.
    local = tomllib.loads((REPO_ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
    html = (REPO_ROOT / "site" / "index.html").read_text(encoding="utf-8")
    live = {key: json.loads(value) for key, value in re.findall(r'"theme\.(\w+)":\s*([^,\n]+),', html)}
    assert live == local
