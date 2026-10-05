"""Seed the vendor reference manifest from the corpus and mainline targets.

The seed is a curated starting point (design.md, C3): explicit family
definitions pick a reference DTB and variant DTBs from the committed corpus and
map each family to a mainline target. The generated ``manifest.json`` is then
the source of truth.
"""

import argparse
import json
import os
import re
import sys

from . import config
from .catalog import load_profiles

__all__ = ["build_manifest", "main"]

# Curated families: id -> reference/variant corpus md5s and mainline target.
_SEED = [
    {
        "id": "k36",
        "names": ["Kinhank K36", "EE clone", "R36 Pro", "R36 Max", "MyMini"],
        "reference": "44a2d5ff435eadee4df36f1a4417ad45",
        "variants": [
            "46d4451874ef5c8803fa053a875c9ef7",
            "6de588c4eda969c2487402a4823ca60a",
            "38644ce69040902198adb12228554cd0",
            "58d8d25265f48e659a82b4ce9b13f3f8",
            "320555247f7e911cb5c8e1ef7899776e",
            "5cb5429b5418aa71b730501786578d04",
            "d537aac0ea2a890b4355f8956f63c522",
            "7fddf9a2c058c9e93aeb4253212cb4f7",
            "817c46f2eb368ace200578c00f841d88",
            "71d96e48f8d6f1ae3e184c34023747b3",
            "f85c9c1b11dc0b6217bdaec751be88b9",
        ],
        "mainline_target": "eeclone",
    },
    {
        "id": "r36s",
        "names": ["Game Console R36S"],
        "reference": "aac91336edc54ec6b5db419e109faeff",
        "variants": [
            "52f7bab18a80ade8ecc3750e433759e8",
            "4bda9144fd99caba740c22b965adfb82",
            "7bb9bbed82399a69ab5077578fe0e7e4",
            "c57646a895871599aa5dd1558e1fb810",
            "b6a5316fca609eaf2179152ed38499b5",
        ],
        "external_variants": [
            "data/vendor_refs/aeolusux/r36s-panel1-rk3326-r35s-linux.dtb",
            "data/vendor_refs/aeolusux/r36s-panel2-rk3326-r35s-linux.dtb",
            "data/vendor_refs/aeolusux/r36s-panel3-rk3326-r35s-linux.dtb",
            "data/vendor_refs/aeolusux/r36s-panel4-rk3326-r35s-linux.dtb",
            "data/vendor_refs/aeolusux/r36s-panel5-rk3326-r35s-linux.dtb",
            "data/vendor_refs/aeolusux/r36s-panel6-rk3326-r35s-linux.dtb",
        ],
        "mainline_target": "r36s",
    },
    {
        "id": "odroid_go2",
        "names": ["ODROID-GO Advance"],
        "reference": "0e904ab573e133d1032bc84c7a891ed1",
        "variants": [
            "0ff3c70f0eb5806d2846bd860ec19cd7",
            "25c12815f1f51a335e34718d59be4553",
        ],
        "mainline_target": "odroid_go2",
    },
    {
        "id": "rgb20s",
        "names": ["Powkiddy RGB20S"],
        "reference": "8fe9bc9c28c1a38cc9012e201d060de6",
        "variants": [],
        "external_variants": [
            "data/vendor_refs/aeolusux/rgb20s-rk3326-rgb20s-linux.dtb",
        ],
        "mainline_target": "rgb20s",
    },
    {
        "id": "xu10",
        "names": ["MagicX XU10"],
        "reference": "e1dab0ed13d58664a63ec48f8c23a1a3",
        "variants": [],
        "mainline_target": "xu10",
    },
    {
        "id": "gkd_pixel2",
        "names": ["GameKiddy GKD Pixel2"],
        "reference": "19a20162ea4c68c7df1f8cc78e7cfc72",
        "variants": [],
        "mainline_target": "gkd_pixel2",
    },
    {
        "id": "rg351v",
        "names": ["Anbernic RG351V"],
        "reference": "30e4ca58f038176d05cff579712eb2eb",
        "variants": [
            "72b5974948f54e6bf0730a9abc76bcbe",
            "88579700f5019e7291b0090292d1440a",
        ],
        "mainline_target": "rg351v",
    },
]

_MD5_RE = re.compile(r"^([0-9a-f]{32})-", re.IGNORECASE)


def _filenames_by_md5(user_dtbs_dir):
    mapping = {}
    for name in sorted(os.listdir(user_dtbs_dir)):
        match = _MD5_RE.match(name)
        if match:
            mapping.setdefault(match.group(1).lower(), name)
    return mapping


def _dtb_ref(md5, filenames):
    name = filenames.get(md5)
    if name is None:
        raise ValueError(f"corpus DTB not found for md5 {md5}")
    return os.path.join("user_dtbs", name)


def build_manifest(user_dtbs_dir=None):
    """Return the seeded manifest dict."""
    user_dtbs_dir = user_dtbs_dir or config.USER_DTBS_DIR
    filenames = _filenames_by_md5(user_dtbs_dir)
    soc, profiles = load_profiles()
    known_targets = {profile["id"] for profile in profiles}
    families = []
    for entry in _SEED:
        if entry["mainline_target"] not in known_targets:
            raise ValueError(
                f"family {entry['id']} targets unknown mainline profile "
                f"{entry['mainline_target']}"
            )
        families.append(
            {
                "id": entry["id"],
                "names": list(entry["names"]),
                "reference": _dtb_ref(entry["reference"], filenames),
                "variants": [
                    *(_dtb_ref(md5, filenames) for md5 in entry["variants"]),
                    *(entry.get("external_variants") or []),
                ],
                "mainline_target": entry["mainline_target"],
                "provenance": [
                    {"source": "corpus"},
                    *([{"source": "AeolusUX/R36S-DTB"}] if entry.get("external_variants") else []),
                ],
            }
        )
    return {"version": 1, "soc": soc, "families": families}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Seed the vendor reference manifest.")
    parser.add_argument("--user-dtbs", default=config.USER_DTBS_DIR)
    parser.add_argument("--out", default=config.VENDOR_REFS_MANIFEST)
    args = parser.parse_args(argv)
    manifest = build_manifest(args.user_dtbs)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(f"wrote {args.out} with {len(manifest['families'])} families")
    return 0


if __name__ == "__main__":
    sys.exit(main())
