"""Curated knowledge base of vendored external DTBs, families, and names.

Each SoC has its own committed ``data/vendor_refs/<soc>/curated.json`` recording,
per DTB, the human name, the upstream source and source-relative path, and the
curated family.  This module vendors those DTBs under
``data/vendor_refs/<soc>/<source>/`` and expands the crosswalk into that SoC's
``manifest.json``.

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
from .families import FamilyYamlError, construct, load_families

__all__ = [
    "build_manifest",
    "construct_manifest",
    "fetch_curated",
    "inventory_from_curated",
    "load_curated",
    "vendored_abspath",
    "vendored_relpath",
    "verify_vendored",
    "write_manifest",
]

_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


def curated_socs():
    """SoCs that have a committed curated inventory."""
    try:
        names = os.listdir(config.VENDOR_REFS_DIR)
    except OSError:
        return []
    return sorted(
        name
        for name in names
        if os.path.isfile(config.curated_file(name))
    )


def _iter_curated_dtbs(curated):
    """Yield every DTB record in the crosswalk, whatever its schema version."""
    if "dtbs" in curated:
        yield from curated["dtbs"]
        return
    for family in curated.get("families", []):
        yield from family.get("variants", [])


def load_curated(soc, path=None):
    path = path or config.curated_file(soc)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _safe_segment(text):
    cleaned = _SAFE_RE.sub("_", text).strip("_")
    return cleaned or "dtb"


def vendored_relpath(soc, source, md5, source_path):
    """Return the repo-relative path a curated DTB is vendored at."""
    base = _safe_segment(os.path.basename(source_path))
    return os.path.join("data", "vendor_refs", soc, source, f"{md5}__{base}")


def vendored_abspath(rel_path):
    return os.path.join(config.ROOT, rel_path)


def inventory_from_curated(soc, curated):
    """Flatten a SoC's crosswalk into a deduplicated DTB inventory.

    Each entry is ``{md5, name, source, path, aliases, family}``; ``path`` is
    absolute and ``family`` is the curated family id, kept as review metadata for
    the construction report.
    """
    entries = {}

    def add(md5, name, source, source_path, aliases, family):
        rel = vendored_relpath(soc, source, md5, source_path)
        entry = entries.get(md5)
        if entry is None:
            entries[md5] = {
                "md5": md5,
                "name": name,
                "source": source,
                "path": vendored_abspath(rel),
                "aliases": list(aliases),
                "family": family,
            }
            return
        for alias in aliases:
            if alias not in entry["aliases"]:
                entry["aliases"].append(alias)

    if "dtbs" in curated:
        for dtb in curated["dtbs"]:
            add(
                dtb["md5"],
                dtb.get("name"),
                dtb.get("source"),
                dtb["source_path"],
                dtb.get("aliases") or [],
                dtb.get("family"),
            )
    else:
        for family in curated.get("families", []):
            for variant in family.get("variants", []):
                add(
                    variant["md5"],
                    variant.get("name"),
                    variant.get("source"),
                    variant["source_path"],
                    variant.get("aliases") or [],
                    family.get("id"),
                )
    return [entries[md5] for md5 in sorted(entries)]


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


def fetch_curated(soc, curated, dest_root=None, cache_dir=None, force=False):
    """Download every curated DTB of one SoC that is not already vendored.

    Returns the number of files written.  Requires network access.
    """
    dest_root = dest_root or config.ROOT
    sources = curated.get("sources", {})
    written = 0
    for variant in _iter_curated_dtbs(curated):
        source = variant["source"]
        descriptor = sources[source]
        rel = vendored_relpath(soc, source, variant["md5"], variant["source_path"])
        out = os.path.join(dest_root, rel)
        if os.path.exists(out) and not force:
            continue
        os.makedirs(os.path.dirname(out), exist_ok=True)
        data = _read_bytes(_raw_url(descriptor, variant["source_path"]), cache_dir)
        with open(out, "wb") as handle:
            handle.write(data)
        written += 1
    return written


def construct_manifest(soc, curated=None, families=None):
    """Seed-construct one SoC's manifest and return ``(manifest, report)``."""
    curated = curated or load_curated(soc)
    seeds = families if families is not None else load_families(config.families_file(soc))
    inventory = inventory_from_curated(soc, curated)
    manifest_families, report = construct(inventory, seeds, group=soc)
    manifest = {
        "version": 2,
        "sources": curated.get("sources", {}),
        "families": manifest_families,
    }
    return manifest, report


def build_manifest(soc, curated=None, families=None):
    """Construct the manifest the service consumes for one SoC."""
    return construct_manifest(soc, curated, families)[0]


def verify_vendored(soc, curated, root=None):
    """Return the list of curated variants whose vendored DTB is missing."""
    root = root or config.ROOT
    missing = []
    for variant in _iter_curated_dtbs(curated):
        rel = vendored_relpath(soc, variant["source"], variant["md5"], variant["source_path"])
        if not os.path.exists(os.path.join(root, rel)):
            missing.append(rel)
    return missing


def write_manifest(soc, curated=None, families=None, path=None, report_path=None):
    manifest, report = construct_manifest(soc, curated, families)
    path = path or config.manifest_file(soc)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True)
        handle.write("\n")
    report_path = report_path or config.report_file(soc)
    with open(report_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write("\n")
    return manifest, report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the curated knowledge base.")
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch", help="download curated DTBs (network)")
    fetch.add_argument("--cache-dir", default=None)
    fetch.add_argument("--force", action="store_true")
    sub.add_parser("build", help="construct manifest.json from inventory and families.yaml")
    sub.add_parser("verify", help="check every curated DTB is vendored")
    args = parser.parse_args(argv)

    socs = curated_socs()
    if args.command == "fetch":
        written = 0
        for soc in socs:
            written += fetch_curated(
                soc, load_curated(soc), cache_dir=args.cache_dir, force=args.force
            )
        print(f"vendored {written} DTBs")
        return 0
    if args.command == "build":
        total = 0
        for soc in socs:
            try:
                manifest, report = write_manifest(soc)
            except FamilyYamlError as exc:
                print(f"error: {exc}")
                return 1
            variants = sum(len(family["variants"]) for family in manifest["families"])
            total += variants
            print(f"wrote {config.manifest_file(soc)}")
            print(f"  families: {len(manifest['families'])}, variants: {variants}")
            print(f"  report: {config.report_file(soc)}")
            for family in report["families"]:
                print(
                    f"  [{family['size']:3d}] {family['name']} "
                    f"(reference {family['reference'][:8]})"
                )
            for family in report["new_families"]:
                print(
                    f"  NEW [{family['size']:3d}] {family['name']} "
                    f"(medoid {family['reference'][:8]})"
                )
            if report["moved"]:
                print(f"  moved between families: {len(report['moved'])}")
        return 0
    missing = []
    for soc in socs:
        missing.extend(verify_vendored(soc, load_curated(soc)))
    if missing:
        print(f"missing {len(missing)} curated DTBs:")
        for rel in missing[:20]:
            print(f"  - {rel}")
        return 1
    print("all curated DTBs are vendored")
    return 0


if __name__ == "__main__":
    sys.exit(main())
