"""Device knowledge: which DTBs the service already recognizes.

A DTB is "known" when its md5 is a curated manifest md5 (a committed reference
or variant, across any SoC) or carries a community label.  The live store is
deliberately not part of this test: every upload is stored, so the store cannot
distinguish a known device from a first-time upload.
"""

import hashlib
import os
import time

from . import config

__all__ = ["curated_md5s", "is_known", "known_md5s", "write_label"]


def _file_md5(path):
    try:
        with open(path, "rb") as handle:
            return hashlib.md5(handle.read()).hexdigest()
    except OSError:
        return None


def _md5s_of(families):
    md5s = set()
    for family in families:
        reference = _file_md5(family["reference"])
        if reference:
            md5s.add(reference)
        for variant in family["variants"]:
            md5 = variant.get("md5") or _file_md5(variant["path"])
            if md5:
                md5s.add(md5)
    return md5s


def curated_md5s(families):
    """md5 set of every committed reference and variant DTB across SoCs."""
    return frozenset(_md5s_of(families or []))


def _runtime_label_md5s(labels_dir=None):
    labels_dir = labels_dir or config.LABELS_DIR
    md5s = set()
    try:
        names = os.listdir(labels_dir)
    except OSError:
        return md5s
    for name in names:
        prefix = name.split("-", 1)[0]
        if len(prefix) == 32:
            md5s.add(prefix.lower())
    return md5s


def known_md5s(catalog=None, families=None, labels_dir=None):
    """Curated md5s plus the md5s carrying a community or runtime label."""
    labels = (catalog or {}).get("community_labels") or {}
    return (
        set(curated_md5s(families))
        | set(labels)
        | _runtime_label_md5s(labels_dir)
    )


def is_known(md5, catalog=None, families=None, labels_dir=None):
    return md5 in known_md5s(catalog, families, labels_dir)


def write_label(md5, name, labels_dir=None):
    """Persist a user-provided device name as a feedback-compatible report."""
    labels_dir = labels_dir or config.LABELS_DIR
    os.makedirs(labels_dir, exist_ok=True)
    filename = f"{md5}-{time.time()}"
    path = os.path.join(labels_dir, filename)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(f"`{filename}`\nweb label\ndev: `{name}`\n")
    return path
