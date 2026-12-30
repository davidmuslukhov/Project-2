"""Find or relaunch a Python interpreter that can import Panda3D."""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Optional

_BOOTSTRAP_FLAG = "REFLUX_PANDA_BOOTSTRAP"


def _enable_user_site() -> None:
    """Put the per-user site-packages folder on sys.path when it is missing."""
    try:
        import site

        user_site = site.getusersitepackages()
    except Exception:
        return
    if user_site and user_site not in sys.path and os.path.isdir(user_site):
        sys.path.insert(0, user_site)


def _can_import_panda3d() -> bool:
    """Return True when this interpreter can import Panda3D."""
    try:
        import panda3d  # noqa: F401
        import direct  # noqa: F401
        return True
    except ImportError:
        return False


def _python_with_panda3d() -> Optional[str]:
    """Find a local Python install that can import Panda3D."""
    candidates = [
        sys.executable,
        r"C:\Python313\python.exe",
        r"C:\Python312\python.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python313\python.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python312\python.exe"),
    ]
    seen: set[str] = set()
    for candidate in candidates:
        if not candidate:
            continue
        path = os.path.abspath(candidate)
        if path in seen or not os.path.isfile(path):
            continue
        seen.add(path)
        try:
            result = subprocess.run(
                [path, "-c", "import panda3d,direct"],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if result.returncode == 0:
                return path
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def _ensure_panda3d(entry: Optional[str] = None) -> None:
    """Relaunch under a Panda3D-capable interpreter, or exit with a clear error."""
    _enable_user_site()
    if _can_import_panda3d():
        return

    script = os.path.abspath(entry or (sys.argv[0] if sys.argv and sys.argv[0] else __file__))
    if os.environ.get(_BOOTSTRAP_FLAG) != "1":
        target = _python_with_panda3d()
        if target:
            env = os.environ.copy()
            env[_BOOTSTRAP_FLAG] = "1"
            raise SystemExit(
                subprocess.call(
                    [target, script, *sys.argv[1:]],
                    env=env,
                )
            )

    sys.stderr.write(
        "Drink Roulette needs Panda3D.\n"
        "This Python does not have it installed:\n"
        f"  {sys.executable}\n"
        "Install it with:\n"
        "  python -m pip install --user panda3d\n"
        "Or run the interpreter that already has it, for example:\n"
        "  C:\\Python313\\python.exe reflux_panda3d.py\n"
    )
    if sys.stdin is not None and sys.stdin.isatty():
        try:
            input("Press Enter to close...")
        except EOFError:
            pass
    raise SystemExit(1)
