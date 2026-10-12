## Context

See proposal.md - Why. Constraints that shape the approach:

- This change assumes the per-SoC layout and `kb` resolution from
  `per-soc-knowledge-base`; it adds rk3562 directories and rows rather than new
  mechanisms.
- rk3562 device trees ship in `develop-5.10`, `develop-6.1`, `develop-6.6`, and
  `develop-6.12`, and are absent from `develop-4.19` and `develop-4.4`.
- Verified by compiling the synthetic base on all four branches: `rk3562.dtsi` +
  `rk3562-linux.dtsi` produce a base with **no** unresolved board labels, so no
  `stubs` are needed (unlike rk356x's `vdd_logic`).
- The query DTB `3ac1997245a2697f9cedf93000689fa4` reaches coverage 0.81 against
  the rk3562 bases (well above `BASE_MATCH_FLOOR`), and the sibling
  `2cc3cda39805483d2c213573e98a35fb` has identity similarity 0.9994 to it,
  differing only in panel `rotation` and an i2s pinctrl group.

## Goals / Non-Goals

**Goals:**
- Make rk3562 uploads base-stripped and identifiable as an "RG52 mini" family.
- Reuse the per-SoC mechanisms from `per-soc-knowledge-base` with no new code
  paths beyond the rk3562 branch rows.

**Non-Goals:**
- rk3562 mainline targets or overlay generation.
- Fingerprint vocabulary for rk3562 (the root SoC is already derived generically).
- rk3566/rk3568 families or profiles.

## Decisions

### rk3562 branch set is 5.10, 6.1, 6.6, 6.12
`build_bases` gains an `_RK3562_BRANCHES` tuple matching the branches that ship
rk3562 trees; no row is created for 4.19 or 4.4, mirroring how rk356x omits 4.4.
Alternative: register 4.19 too (rejected - the files do not exist, and a
fabricated base would not correspond to any board).

### Synthetic SoC base with no stubs
Each rk3562 row includes `rk3562.dtsi` and `rk3562-linux.dtsi` with an empty
`stubs` tuple, because the rk3562 SoC dtsi is self-contained. This is verified by
the successful compile, and a test asserts the rk3562 rows carry no stubs.
Alternative: a defensive stub set (rejected - no label is unresolved, and an
unused stub would add a spurious node).

### Both RG52 mini DTBs are vendored; the first is canonical
`3ac199…` is declared first in `families.yaml` and is the canonical reference;
`2cc3cd…` is a second declared reference (and therefore a variant) so both
boards stay in one family. Because the two are near-identical, seeded
construction would assign the sibling to the family regardless; declaring it as a
reference makes the membership explicit and stable. Alternative: vendor only the
canonical DTB (rejected - the sibling would remain an unnamed corpus entry and
could drift between families if a new family is seeded).

### No mainline target
`families.yaml` omits `target` for `rg52mini`; the family identifies without an
actionable target. `catalog.validate_targets` already accepts target-less
families, and the device-catalog spec already covers the no-target case.
Alternative: add an rk3562 mainline profile (rejected - out of scope, and no
reviewed rk3562 mainline DTS exists).

### Locally sourced vendoring reuses the `local` source
The two DTBs are copied to `data/vendor_refs/rk3562/local/<md5>__<name>.dtb` and
recorded in the rk3562 `curated.json` with `source: local`, exactly as CB-408 and
RG503 were promoted. `curated fetch` cannot fetch `local` (no upstream), so the
copy is committed directly. Alternative: a new source descriptor (rejected -
duplicates the existing local mechanism).

## Risks / Trade-offs

- [The sibling DTB could be judged a separate family by the identity metric] ->
  verified 0.9994 similarity; a construction-report check confirms it lands in
  `rg52mini` and the "moved" list is empty.
- [The base bytes depend on the exact BSP tree revision] -> the manifest records
  the branch in `revision`; regenerate only on demand.
- [Four new committed base DTBs grow the repo ~0.6 MB] -> acceptable; mirrors the
  rk356x bases.
- [The RG52 mini family is non-actionable] -> intended; the device-catalog spec
  already handles target-less families.

## Migration Plan

1. Add `_RK3562_BRANCHES` + rows to `build_bases`; build into `data/bases/rk3562/`.
2. Vendor both DTBs under `data/vendor_refs/rk3562/local/`; add `curated.json`
   entries and the `rg52mini` `families.yaml` seed.
3. Run `dtbid.curated build` for rk3562, then rebuild the rk3562 catalog.
4. Verify the RG52 mini upload renders base-stripped and identifies as
   `rg52mini`; rollback is reverting the added data files and branch rows.

## Open Questions

None blocking.
