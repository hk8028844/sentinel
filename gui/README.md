# Sentinel GUI

Multi-page 3D command centre for the Sentinel simulation. It talks to the real Python classes
(EpisodeRunner, PolicyParser, AuditLog); there is no second engine and no mock data.

Start (live runs need CybORG, so use the CybORG Python):

    D:\Coding\SC_Project\cage-challenge-4\venv\Scripts\python.exe scripts\serve_gui.py
    -> http://127.0.0.1:8000

With any other Python 3.10+ (antlr4 installed) it still opens saved episodes and validates policies.
Three.js r128 (MIT) and the Inter / JetBrains Mono fonts (OFL) are bundled in gui/js/vendor and gui/fonts,
so the GUI works offline. Without WebGL the 3D view shows a notice and every other page still works.

Pages: Command Centre, Live Simulation (policy/seed/length/workers, progress, saved episodes),
3D Network, Defender Agents, Policy Studio (real ANTLR validation), Analytics & Evaluation,
Audit Trail, System Information. The replay bar at the bottom drives every page from one step.

Limits, stated openly: no cancel for a running episode (CybORG cannot be stopped safely); the
engine does not record which rule fired, so none is highlighted; the 10-seed evaluation chart is
the *recorded* result from docs/evaluation_results.md, not a live run; the 3D view and layout
could not be tested in a browser by the author of this change, only the data logic and the page
rendering (jsdom) and the backend (pytest).

Tests: `python -m pytest tests/test_gui_api.py tests/test_gui_model.py` (the second needs Node).
`legacy-viewer.html` is the previous single-file viewer, kept for reference.
