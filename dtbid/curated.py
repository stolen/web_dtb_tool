"""Curated knowledge base of vendored external DTBs, families, and names.

``data/vendor_refs/curated.json`` is the committed source of truth: it records,
per family, the curated variant DTBs with their human names, the upstream source
and repo-relative path, and the reference (medoid) variant.  This module vendors
those DTBs under ``data/vendor_refs/<source>/`` and expands the crosswalk into
the ``manifest.json`` the rest of the service consumes.

Network access is only needed for ``fetch``; ``build`` is offline.
"""

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request

from . import config

__all__ = [
    "build_manifest",
    "fetch_curated",
    "load_curated",
    "vendored_abspath",
    "vendored_relpath",
    "verify_vendored",
    "write_manifest",
]

CURATED_FILE = os.path.join(config.VENDOR_REFS_DIR, "curated.json")
_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


def load_curated(path=None):
    path = path or CURATED_FILE
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _safe_segment(text):
    cleaned = _SAFE_RE.sub("_", text).strip("_")
    return cleaned or "dtb"


def vendored_relpath(source, md5, source_path):
    """Return the repo-relative path a curated DTB is vendored at."""
    base = _safe_segment(os.path.basename(source_path))
    return os.path.join("data", "vendor_refs", source, f"{md5}__{base}")


def vendored_abspath(rel_path):
    return os.path.join(config.ROOT, rel_path)


def _raw_url(descriptor, source_path):
    quoted = urllib.parse.quote(source_path)
    return (
        f"https://raw.githubusercontent.com/{descriptor['repo']}/"
        f"{descriptor['branch']}/{quoted}"
    )


def _read_bytes(url, cache_dir=None):
    if cache_dir:
        cached = os.path.join(cache_dir, urllib.parse.unquote(url.rsplit("/", 1)[-1]))
        if os.path.exists(cached):
            with open(cached, "rb") as handle:
                return handle.read()
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310
        return response.read()


def fetch_curated(curated, dest_root=None, cache_dir=None, force=False):
    """Download every curated DTB that is not already vendored.

    Returns the number of files written.  Requires network access.
    """
    dest_root = dest_root or config.ROOT
    sources = curated.get("sources", {})
    written = 0
    for family in curated["families"]:
        for variant in family["variants"]:
            source = variant["source"]
            descriptor = sources[source]
            rel = vendored_relpath(source, variant["md5"], variant["source_path"])
            out = os.path.join(dest_root, rel)
            if os.path.exists(out) and not force:
                continue
            os.makedirs(os.path.dirname(out), exist_ok=True)
            data = _read_bytes(_raw_url(descriptor, variant["source_path"]), cache_dir)
            with open(out, "wb") as handle:
                handle.write(data)
            written += 1
    return written


def build_manifest(curated):
    """Expand the curated crosswalk into a manifest the service consumes."""
    families = []
    for family in curated["families"]:
        variants = []
        for variant in family["variants"]:
            rel = vendored_relpath(variant["source"], variant["md5"], variant["source_path"])
            entry = {
                "name": variant["name"],
                "path": rel,
                "md5": variant["md5"],
                "source": variant["source"],
            }
            if variant.get("aliases"):
                entry["aliases"] = list(variant["aliases"])
            variants.append(entry)
        reference = next(
            (v["path"] for v in variants if v["md5"] == family["reference_md5"]),
            None,
        )
        if reference is None and variants:
            reference = variants[0]["path"]
        manifest_family = {
            "id": family["id"],
            "names": list(family["names"]),
            "reference": reference,
            "variants": variants,
            "provenance": [
                {"source": source}
                for source in sorted({v["source"] for v in variants})
            ],
        }
        if family.get("mainline_target"):
            manifest_family["mainline_target"] = family["mainline_target"]
        families.append(manifest_family)
    return {
        "version": 2,
        "soc": curated.get("soc", "rk3326"),
        "sources": curated.get("sources", {}),
        "families": families,
    }


def verify_vendored(curated, root=None):
    """Return the list of curated variants whose vendored DTB is missing."""
    root = root or config.ROOT
    missing = []
    for family in curated["families"]:
        for variant in family["variants"]:
            rel = vendored_relpath(variant["source"], variant["md5"], variant["source_path"])
            if not os.path.exists(os.path.join(root, rel)):
                missing.append(rel)
    return missing


def write_manifest(curated=None, path=None):
    curated = curated or load_curated()
    manifest = build_manifest(curated)
    path = path or config.VENDOR_REFS_MANIFEST
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the curated knowledge base.")
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="download curated DTBs (network)")
    fetch.add_argument("--cache-dir", default=None)
    fetch.add_argument("--force", action="store_true")
    sub.add_parser("build", help="write manifest.json from the curated crosswalk")
    sub.add_parser("verify", help="check every curated DTB is vendored")
    args = parser.parse_args(argv)

    curated = load_curated()
    if args.command == "fetch":
        written = fetch_curated(curated, cache_dir=args.cache_dir, force=args.force)
        print(f"vendored {written} DTBs")
        return 0
    if args.command == "build":
        manifest = write_manifest(curated)
        variants = sum(len(family["variants"]) for family in manifest["families"])
        print(f"wrote {config.VENDOR_REFS_MANIFEST}")
        print(f"  families: {len(manifest['families'])}, variants: {variants}")
        return 0
    missing = verify_vendored(curated)
    if missing:
        print(f"missing {len(missing)} curated DTBs:")
        for rel in missing[:20]:
            print(f"  - {rel}")
        return 1
    print("all curated DTBs are vendored")
    return 0


if __name__ == "__main__":
    sys.exit(main())
