"""Registry of reference base device trees used to strip common SoC content.

Each base pairs a compiled reference DTB with the SoC-level source files that a
reconstructed board DTS should ``#include``. The registry is a JSON manifest so
it can be regenerated offline and committed.
"""

import json
import os

_REQUIRED = ("id", "soc", "channel", "includes", "dtb")


class BaseError(ValueError):
    """Raised when the base manifest is malformed or references a missing file."""


def _parse_base(entry, base_dir):
    if not isinstance(entry, dict):
        raise BaseError("base entry must be a mapping")
    missing = [key for key in _REQUIRED if key not in entry]
    if missing:
        raise BaseError(f"base entry missing keys: {', '.join(missing)}")
    includes = entry["includes"]
    if not isinstance(includes, list) or not includes or not all(
        isinstance(item, str) and item for item in includes
    ):
        raise BaseError("base 'includes' must be a non-empty list of strings")
    dtb = os.path.join(base_dir, entry["dtb"])
    if not os.path.exists(dtb):
        raise BaseError(f"base dtb not found: {dtb}")
    return {
        "id": entry["id"],
        "soc": entry["soc"],
        "channel": entry["channel"],
        "source": entry.get("source"),
        "revision": entry.get("revision") or entry["channel"],
        "includes": list(includes),
        "dtb": dtb,
    }


def load_registry(manifest_path=None):
    """Load and validate the base manifest, returning a list of base dicts."""
    if manifest_path is None:
        from . import config

        manifest_path = config.BASES_MANIFEST

    with open(manifest_path, encoding="utf-8") as handle:
        data = json.load(handle)

    bases = data.get("bases") if isinstance(data, dict) else None
    if not isinstance(bases, list):
        raise BaseError("manifest must contain a 'bases' list")

    base_dir = os.path.dirname(os.path.abspath(manifest_path))
    return [_parse_base(entry, base_dir) for entry in bases]


__all__ = ["BaseError", "load_registry"]
