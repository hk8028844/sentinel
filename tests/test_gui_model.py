"""Runs the GUI's JavaScript data-logic tests (gui/tests/model.test.mjs) when Node is installed."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_gui_model_logic_in_node():
    out = subprocess.run(["node", str(ROOT / "gui/tests/model.test.mjs")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr + out.stdout
