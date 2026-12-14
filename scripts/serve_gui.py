r"""Starts the Sentinel GUI at http://127.0.0.1:8000  (local only).

Live simulations need CybORG, so start it with the CybORG Python:
    D:\Coding\SC_Project\cage-challenge-4\venv\Scripts\python.exe scripts\serve_gui.py
With any other Python the GUI still opens saved episodes and validates policies.
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
CC4 = Path(os.environ.get("CYBORG_HOME", ROOT.parent / "cage-challenge-4"))
if (CC4 / "CybORG").is_dir():
    sys.path.insert(0, str(CC4))

from sentinel.gui_api.server import cyborg_status, serve  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--port", type=int, default=8000)
a = p.parse_args()
srv = serve(ROOT / "gui", port=a.port)
print(f"Sentinel GUI: http://127.0.0.1:{a.port}   (CybORG available: {cyborg_status()['available']})")
try:
    srv.serve_forever()
except KeyboardInterrupt:
    print("stopped")
