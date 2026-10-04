"""Render a human-readable, reference-resolved DTS via dtspretty."""

import os
import subprocess
import sys

from . import config


def _dts_path(md5):
    return os.path.join(config.DTS_DIR, md5 + ".dts")


def render_dts(md5, dtb_path, force=False):
    """Return the path to a cached readable DTS for a DTB, or None on failure."""
    output = _dts_path(md5)
    if os.path.exists(output) and not force:
        return output

    script = os.path.join(config.DTSPRETTY_DIR, "dtspretty.py")
    if not (os.path.exists(script) and os.path.exists(config.RULES_FILE) and os.path.exists(dtb_path)):
        return None

    try:
        completed = subprocess.run(
            [sys.executable, script, "-r", config.RULES_FILE, dtb_path],
            cwd=config.DTSPRETTY_DIR,
            capture_output=True,
            text=True,
            timeout=180,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if not completed.stdout.strip():
        return None

    os.makedirs(config.DTS_DIR, exist_ok=True)
    with open(output, "w", encoding="utf-8") as handle:
        handle.write(completed.stdout)
    return output


def read_dts(md5):
    path = _dts_path(md5)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()
