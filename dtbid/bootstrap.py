"""Bootstrap: fingerprint the in-repo corpus and build the reference catalog.

Usage:
    python -m dtbid.bootstrap [--user-dtbs DIR] [--var DIR] [--skip-store]

Requires no network access.
"""

import argparse
import os
import sys

from . import config
from .catalog import build_all_catalogs, save_catalog
from .community import clean_filename, suggest_families, write_suggestions
from .fingerprint import InvalidDtb
from .store import Store, UploadTooLarge


def bootstrap_corpus(store, user_dtbs_dir=None, limit=None):
    """Fingerprint and store every file in the corpus. Returns (ok, failures)."""
    user_dtbs_dir = user_dtbs_dir or config.USER_DTBS_DIR
    processed = 0
    failures = []
    if not os.path.isdir(user_dtbs_dir):
        return processed, failures
    entries = sorted(os.listdir(user_dtbs_dir))
    if limit:
        entries = entries[:limit]
    for filename in entries:
        path = os.path.join(user_dtbs_dir, filename)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError as exc:
            failures.append((filename, f"read error: {exc}"))
            continue
        try:
            store.store(data, clean_filename(filename))
            processed += 1
        except (InvalidDtb, UploadTooLarge) as exc:
            failures.append((filename, str(exc)))
    return processed, failures


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the DTB reference catalog.")
    parser.add_argument("--user-dtbs", default=config.USER_DTBS_DIR)
    parser.add_argument("--var", default=config.VAR_DIR)
    parser.add_argument("--skip-store", action="store_true", help="Only build the catalog.")
    parser.add_argument(
        "--skip-suggest",
        action="store_true",
        help="Do not cluster the community corpus for new-family suggestions.",
    )
    args = parser.parse_args(argv)

    store = None
    if not args.skip_store:
        store = Store(
            db_path=os.path.join(args.var, "index.sqlite3"),
            dtb_dir=os.path.join(args.var, "dtbs"),
        )
        processed, failures = bootstrap_corpus(store, args.user_dtbs)
        print(f"fingerprinted {processed} DTBs into {args.var}")
        print(f"parse failures: {len(failures)}")
        for filename, reason in failures[:20]:
            print(f"  - {filename}: {reason}")
        backfilled = store.backfill_blobs()
        print(f"backfilled token blobs for {backfilled} DTBs")
        print(f"store contains {store.count()} unique DTBs")

    catalogs = build_all_catalogs()
    for catalog in catalogs.values():
        path = save_catalog(catalog)
        stats = catalog["stats"]
        print(f"catalog written to {path}")
        print(
            "  reference families: {families} "
            "(reference DTBs: {reference_dtbs}, variants: {variant_dtbs})".format(**stats)
        )
        print(
            "  mainline targets: {mainline_targets} "
            "(sources found: {mainline_sources_found})".format(**stats)
        )
        print(
            "  labeled DTBs: {labeled_dtbs}, distinct community names: "
            "{distinct_community_names}".format(**stats)
        )
        print(
            "  feedback reports: {reports}, labeled: {labeled_reports}, "
            "skipped junk: {skipped_junk}".format(**stats)
        )

    if store is not None and not args.skip_suggest:
        from . import kb

        socs = kb.knowledge_socs()
        families_by_soc = {soc: kb.families(soc) for soc in socs}
        report = suggest_families(
            store, families_by_soc=families_by_soc, catalogs=catalogs
        )
        suggestion_path = write_suggestions(report)
        print(
            "  community: stored {stored}, covered {covered}, "
            "uncovered {uncovered}, proposed families {count}".format(
                count=len(report["proposals"]), **report
            )
        )
        print(f"  new-family suggestions written to {suggestion_path}")
    if store is not None:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
