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

from . import config, socgroups


def _tree_env(soc, bsp):
    """Env var name for a branch's source tree.

    rk3566 and rk3568 share one ``RK356X`` tree per branch because every branch
    ships both SoC dtsi files.
    """
    version = bsp.replace("develop-", "").replace(".", "_")
    prefix = "rk356x" if soc in ("rk3566", "rk3568") else soc
    return f"DTBID_TREE_{prefix.upper()}_{version}"


def _row(soc, bsp, includes, stubs=(), channel="bsp", header_includes=(), stub_before=None):
    """One base row.

    ``id`` is ``<soc>-<channel>-<version>`` so the source channel (``bsp`` now,
    ``mainline`` later) is obvious in the file name; ``revision`` keeps the real
    source branch (e.g. ``develop-5.10``).  ``header_includes`` names
    ``dt-bindings`` headers the synthetic board must pull in, and ``stub_before``
    is the include index a stub root block must precede (needed when an included
    file references stub labels at the top level).
    """
    version = bsp.replace("develop-", "")
    row = {
        "id": f"{soc}-{channel}-{version}",
        "soc": soc,
        "group": socgroups.group(soc),
        "channel": channel,
        "revision": bsp,
        "source": "https://github.com/rockchip-linux/kernel",
        "includes": list(includes),
        "stubs": list(stubs),
        "tree_env": _tree_env(soc, bsp),
        "tree_default": os.path.join(config.ROOT, "kernel", bsp),
    }
    if header_includes:
        row["header_includes"] = list(header_includes)
    if stub_before is not None:
        row["stub_before"] = stub_before
    return row


_RK3326_BRANCHES = (
    "develop-4.4",
    "develop-4.19",
    "develop-5.10",
    "develop-6.1",
    "develop-6.6",
    "develop-6.12",
)
# rk356x does not exist in develop-4.4.
_RK356X_BRANCHES = (
    "develop-4.19",
    "develop-5.10",
    "develop-6.1",
    "develop-6.6",
    "develop-6.12",
)
# rk3562 exists only from develop-5.10 onward.
_RK3562_BRANCHES = (
    "develop-5.10",
    "develop-6.1",
    "develop-6.6",
    "develop-6.12",
)
# Board labels a SoC dtsi references but does not define; a stub node lets the
# synthetic SoC-only base compile.  Every rk356x branch's rkvdec references
# vdd_logic (rk3568.dtsi on 4.19/5.10, rk356x.dtsi on 6.x).
_VDD_LOGIC = ("vdd_logic",)
# develop-4.19's rk3568-linux.dtsi is board-coupled: it overrides board labels at
# the top level and uses dt-bindings macros.  Its base still includes the file
# (so shared SoC-linux content such as cspmu is accounted for), with those board
# labels stubbed ahead of the include.
_BOARD_STUBS = ("hdmi_sound", "hp_det", "rk809_codec", "rk_headset")
# The 4.19 rk3568-linux.dtsi uses GPIO_ACTIVE_HIGH, which no 4.19 SoC dtsi pulls in.
_GPIO_BINDINGS = "<dt-bindings/gpio/gpio.h>"


def _rk356x_includes(soc, bsp):
    return [f"{soc}.dtsi", "rk3568-linux.dtsi"]


def _rk356x_stubs(bsp):
    return _VDD_LOGIC + _BOARD_STUBS if bsp == "develop-4.19" else _VDD_LOGIC


def _rk356x_header_includes(bsp):
    return [_GPIO_BINDINGS] if bsp == "develop-4.19" else []


def _rk356x_stub_before(bsp):
    # The SoC dtsi is one include; the board stubs must precede rk3568-linux.dtsi.
    return 1 if bsp == "develop-4.19" else None


BRANCHES = [
    _row("rk3326", bsp, ["rk3326.dtsi", "rk3326-linux.dtsi"])
    for bsp in _RK3326_BRANCHES
]
BRANCHES += [
    _row(
        soc,
        bsp,
        _rk356x_includes(soc, bsp),
        _rk356x_stubs(bsp),
        header_includes=_rk356x_header_includes(bsp),
        stub_before=_rk356x_stub_before(bsp),
    )
    for soc in ("rk3566", "rk3568")
    for bsp in _RK356X_BRANCHES
]
# rk3562's SoC dtsi is self-contained, so no stub labels are needed.
BRANCHES += [
    _row("rk3562", bsp, ["rk3562.dtsi", "rk3562-linux.dtsi"])
    for bsp in _RK3562_BRANCHES
]

DTS_SUBDIR = os.path.join("arch", "arm64", "boot", "dts", "rockchip")


class BuildError(RuntimeError):
    """Raised when a base cannot be built."""


def _stub_lines(label, leading_blank):
    lines = ["", ] if leading_blank else []
    lines += [
        f"\t{label}: {label.replace('_', '-')} {{",
        '\t\tcompatible = "regulator-fixed";',
        "\t};",
    ]
    return lines


def _synthetic_board(fields):
    includes = list(fields["includes"])
    header = list(fields.get("header_includes", ()))
    stubs = list(fields.get("stubs", ()))
    split = fields.get("stub_before")

    lines = ["/dts-v1/;"]
    lines += [f"#include {name}" for name in header]

    if split is None:
        lines += [f'#include "{name}"' for name in includes]
        lines += [
            "",
            "/ {",
            f'\tmodel = "{fields["id"]}";',
            f'\tcompatible = "rockchip,{fields["soc"]}";',
        ]
        for label in stubs:
            lines += _stub_lines(label, leading_blank=True)
        lines += ["};", ""]
        return "\n".join(lines)

    # A stub root block must precede the include whose top-level references bind
    # the stub labels.
    lines += [f'#include "{name}"' for name in includes[:split]]
    lines += ["", "/ {"]
    for label in stubs:
        lines += _stub_lines(label, leading_blank=False)
        lines.append("")
    while lines[-1] == "":
        lines.pop()
    lines += ["};"]
    lines += [f'#include "{name}"' for name in includes[split:]]
    lines += [
        "",
        "/ {",
        f'\tmodel = "{fields["id"]}";',
        f'\tcompatible = "rockchip,{fields["soc"]}";',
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
            handle.write(_synthetic_board(fields))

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
    by_group = {}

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
        group = fields["group"]
        group_dir = os.path.join(out_dir, group)
        os.makedirs(group_dir, exist_ok=True)
        out_dtb = os.path.join(group_dir, fields["id"] + ".dtb")
        _compile_base(fields, tree, out_dtb)
        by_group.setdefault(group, []).append(
            {
                "id": fields["id"],
                "soc": fields["soc"],
                "group": group,
                "channel": fields["channel"],
                "revision": fields["revision"],
                "source": fields["source"],
                "includes": fields["includes"],
                "dtb": os.path.basename(out_dtb),
            }
        )

    written = []
    for group, entries in sorted(by_group.items()):
        manifest = {"version": 1, "bases": entries}
        manifest_path = os.path.join(out_dir, group, "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=2)
            handle.write("\n")
        written.append((manifest_path, entries))
    return written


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
        written = build(args.out, overrides, args.only)
    except BuildError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    total = 0
    for manifest_path, entries in written:
        total += len(entries)
        print(f"wrote {manifest_path} ({len(entries)} bases)")
        for entry in entries:
            print(f"  - {entry['id']} ({', '.join(entry['includes'])})")
    print(f"total {total} bases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
