"""Offline regeneration of the reference base registry.

For each configured ``(SoC, BSP branch)`` this compiles a minimal synthetic base
board that includes exactly the source files a reconstructed board DTS should
``#include``, producing a base DTB (with ``__symbols__`` for canonicalization)
and a manifest under ``data/bases/``.

Requires ``cpp`` and ``dtc`` plus a checkout of each vendor tree. Trees are
resolved from ``DTBID_TREE_*`` environment variables or ``--tree id=path``.

Usage:
    python -m dtbid.build_bases [--out DIR] [--tree ID=PATH] [--only ID]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from . import config

BRANCHES = [
    {
        "id": "rk3326-develop-4.4",
        "soc": "rk3326",
        "bsp": "develop-4.4",
        "source": "https://github.com/rockchip-linux/kernel",
        "includes": ["rk3326.dtsi", "rk3326-linux.dtsi"],
        "tree_env": "DTBID_TREE_RK3326_4_4",
        "tree_default": "",
    },
    {
        "id": "rk3326-develop-4.19",
        "soc": "rk3326",
        "bsp": "develop-4.19",
        "source": "https://github.com/rockchip-linux/kernel",
        "includes": ["rk3326.dtsi", "rk3326-linux.dtsi"],
        "tree_env": "DTBID_TREE_RK3326_4_19",
        "tree_default": "",
    },
    {
        "id": "rk3326-develop-5.10",
        "soc": "rk3326",
        "bsp": "develop-5.10",
        "source": "https://github.com/rockchip-linux/kernel",
        "includes": ["rk3326.dtsi", "rk3326-linux.dtsi"],
        "tree_env": "DTBID_TREE_RK3326_5_10",
        "tree_default": "/home/stolen/soft/linux-rockchip",
    },
    {
        "id": "rk3326-develop-6.1",
        "soc": "rk3326",
        "bsp": "develop-6.1",
        "source": "https://github.com/rockchip-linux/kernel",
        "includes": ["rk3326.dtsi", "rk3326-linux.dtsi"],
        "tree_env": "DTBID_TREE_RK3326_6_1",
        "tree_default": "",
    },
    {
        "id": "rk3326-develop-6.6",
        "soc": "rk3326",
        "bsp": "develop-6.6",
        "source": "https://github.com/rockchip-linux/kernel",
        "includes": ["rk3326.dtsi", "rk3326-linux.dtsi"],
        "tree_env": "DTBID_TREE_RK3326_6_6",
        "tree_default": "",
    },
    {
        "id": "rk3326-develop-6.12",
        "soc": "rk3326",
        "bsp": "develop-6.12",
        "source": "https://github.com/rockchip-linux/kernel",
        "includes": ["rk3326.dtsi", "rk3326-linux.dtsi"],
        "tree_env": "DTBID_TREE_RK3326_6_12",
        "tree_default": "",
    },
]

DTS_SUBDIR = os.path.join("arch", "arm64", "boot", "dts", "rockchip")


class BuildError(RuntimeError):
    """Raised when a base cannot be built."""


def _synthetic_board(includes, model):
    lines = ["/dts-v1/;"]
    lines += [f'#include "{name}"' for name in includes]
    lines += [
        "",
        "/ {",
        f'\tmodel = "{model}";',
        '\tcompatible = "rockchip,rk3326";',
        "};",
        "",
    ]
    return "\n".join(lines)


def _compile_base(fields, tree, out_dtb):
    subdir = os.path.join(tree, DTS_SUBDIR)
    if not os.path.isdir(subdir):
        raise BuildError(f"device tree subdir not found: {subdir}")

    cpp = shutil.which("cpp")
    dtc = shutil.which("dtc")
    if not cpp or not dtc:
        raise BuildError("both 'cpp' and 'dtc' are required to build bases")

    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, fields["id"] + ".dts")
        with open(src, "w", encoding="utf-8") as handle:
            handle.write(_synthetic_board(fields["includes"], fields["id"]))

        cpp_cmd = [
            cpp,
            "-nostdinc",
            "-I", os.path.join(tree, "include"),
            "-I", subdir,
            "-undef",
            "-D__DTS__",
            "-x", "assembler-with-cpp",
            src,
        ]
        dtc_cmd = [dtc, "-@", "-I", "dts", "-O", "dtb", "-o", out_dtb]

        preprocessed = subprocess.run(cpp_cmd, capture_output=True, text=True)
        if preprocessed.returncode != 0:
            raise BuildError(f"cpp failed for {fields['id']}:\n{preprocessed.stderr}")
        compiled = subprocess.run(
            dtc_cmd, input=preprocessed.stdout, capture_output=True, text=True
        )
        if compiled.returncode != 0:
            raise BuildError(f"dtc failed for {fields['id']}:\n{compiled.stderr}")


def build(out_dir=None, tree_overrides=None, only=None):
    out_dir = out_dir or config.BASES_DIR
    tree_overrides = tree_overrides or {}
    os.makedirs(out_dir, exist_ok=True)
    entries = []

    for fields in BRANCHES:
        if only and fields["id"] != only:
            continue
        tree = (
            tree_overrides.get(fields["id"])
            or os.environ.get(fields["tree_env"])
            or fields["tree_default"]
        )
        if not tree:
            raise BuildError(
                f"no source tree for {fields['id']}; set {fields['tree_env']} or pass --tree"
            )
        out_dtb = os.path.join(out_dir, fields["id"] + ".dtb")
        _compile_base(fields, tree, out_dtb)
        entries.append(
            {
                "id": fields["id"],
                "soc": fields["soc"],
                "bsp": fields["bsp"],
                "source": fields["source"],
                "revision": fields["bsp"],
                "includes": fields["includes"],
                "dtb": os.path.basename(out_dtb),
            }
        )

    manifest = {"version": 1, "bases": entries}
    manifest_path = os.path.join(out_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")
    return manifest_path, entries


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the reference base registry.")
    parser.add_argument("--out", default=config.BASES_DIR)
    parser.add_argument("--tree", action="append", default=[], metavar="ID=PATH")
    parser.add_argument("--only", default=None)
    args = parser.parse_args(argv)

    overrides = {}
    for item in args.tree:
        if "=" not in item:
            parser.error("--tree expects ID=PATH")
        key, value = item.split("=", 1)
        overrides[key] = value

    try:
        manifest_path, entries = build(args.out, overrides, args.only)
    except BuildError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"wrote {manifest_path} ({len(entries)} bases)")
    for entry in entries:
        print(f"  - {entry['id']} ({', '.join(entry['includes'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
