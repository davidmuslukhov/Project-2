#!/usr/bin/env python3
"""Drink Roulette: a three-glass showdown against Femme Soule.

Femme pours three glasses. Drink one. She drinks one of the others.
Reach your Limit and the showdown is lost.
All geometry is generated procedurally.
"""

from __future__ import annotations

import sys

from reflux_bootstrap import _ensure_panda3d

_ensure_panda3d(__file__)

from panda3d.core import loadPrcFileData

from reflux_app import RefluxApp


# ---------------------------------------------------------------------------
# Window defaults
# ---------------------------------------------------------------------------

loadPrcFileData("", "window-title Drink Roulette")
loadPrcFileData("", "win-size 1280 720")
loadPrcFileData("", "sync-video 1")
loadPrcFileData("", "framebuffer-multisample 1")
loadPrcFileData("", "multisamples 4")


def main() -> None:
    """Launch the 3D game."""
    print("Starting Drink Roulette...", flush=True)
    try:
        app = RefluxApp()
        app.run()
    except Exception:
        import traceback
        traceback.print_exc()
        if sys.stdin is not None and sys.stdin.isatty():
            try:
                input("Press Enter to close...")
            except EOFError:
                pass
        raise


if __name__ == "__main__":
    main()
