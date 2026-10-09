## Context

See `proposal.md` for motivation. The relevant current state:

- `overlay_server/rocknix_dtbo.py` is the proven overlay generator. It imports
  the PyPI `fdt` package (pyfdt 0.3.3). Its `make_dtbo(dtb_bytes, flags)`
  always emits a panel fragment, an adc-keys/volume-keys fragment, a joypad
  fragment, and an audio fragment; `flags` only tune variants within those
  groups (`DR*`, `HPi`, `SRs`, `LSi`, `RSi`, `JPmm`, `JPk36`, `Dno`).
- `dtbid/fdt/` is a vendored copy of pyfdt: `__init__.py`, `items.py`, and
  `header.py` are byte-identical to pyfdt 0.3.3; only `misc.py` differs by one
  raw-string regex fix. It exposes `parse_dtb`, `to_dtb`, `get_node`,
  `set_property`, `add_item`, `add_label`, `search`, `exist_node`, and
  `remove_node`, which is the whole API the generator uses.
- `dtbid/app.py` stores every upload during `/identify` (`app.py:152`), so the
  live store cannot distinguish a known device from a first-time upload.
- The catalog exposes `community_labels` (md5 -> names) from `dtb_feedback/`
  (`catalog.py:138`); the manifest exposes family references/variants with
  variant `md5` fields and reference paths whose basenames carry the md5 prefix.
- The result view (`templates/result.html`) has no overlay controls today.

## Goals / Non-Goals

**Goals:**
- A single in-service overlay generator with byte-parity to the legacy server.
- Feature gating (`display`, `gamepad`, `sound`, plus reserved `keys`) so a
  family can start from a minimal overlay.
- Knowledge-gated UI, symptom-driven tuning, a per-upload session, and one
  structured log line per generation.

**Non-Goals:**
- RK3566 or any non-RK3326 SoC. The generator's rk3566 branch is not exercised.
- Changing identification, matching, or the reference catalog content.
- Committing runtime device labels into the tracked `dtb_feedback/` tree.
- A durable analytics pipeline; log lines are the contract.

## Decisions

### D1. Port the generator onto the vendored `dtbid/fdt`
Move `rocknix_dtbo.py` into a new `dtbid/overlay.py`, replacing `import fdt`
with the vendored parser. No new runtime dependency, one FDT implementation, and
byte-identical serialization because the writer is the same code.
*Alternatives:* add pyfdt to `requirements.txt` (duplicates the parser and needs
an unpinned dependency); proxy to `overlay_server` (a second service to run, and
no offline tests); reimplement the writer (needless risk).

### D2. Preserve the legacy flag vocabulary; layer feature gating on top
Internal API: `make_dtbo(dtb_data, flags, features)` where `features` is a subset
of `("display", "gamepad", "sound", "keys")` and `flags` is the legacy tuning
list. Each feature group guards its own fragment construction. Parity tests call
with all features enabled, which reproduces the legacy unconditional emission.
The legacy `odroidgo3` early return (panel only) is preserved.
*Alternatives:* only gate by flags (cannot express "display only"); rewrite the
option model (breaks parity and the URL/issue mapping).

### D3. Feature groups map to existing generator sections
- `display` -> panel description, rotation, and reset/power/enable GPIO fragments.
- `gamepad` -> joypad overlay, MyMini switch, and stick inversion. Inversion is
  per axis (`LSxi`/`LSyi`/`RSxi`/`RSyi`, i.e. left/right horizontal/vertical);
  the legacy `LSi`/`RSi` remain as combined aliases (`LSi` = `LSxi`+`LSyi`) so
  byte-parity holds. The left axes keep the vendor default-inversion behavior,
  so a per-axis flag toggles relative to that default exactly as `LSi` did.
- `sound` -> hp-detection fragment, amplifier/simple routing.
- `keys` -> the adc-keys disable plus GPIO volume keys (today triggered by the
  adc-keys heuristic). When `keys` is off, that fragment is omitted.
The issue guidance sets tuning flags within an enabled feature.

### D4. Per-family defaults live in data
New `data/overlay_defaults.yaml` with a top-level `default` list and optional
per-family overrides keyed by family id, loaded the same way as
`mainline_profiles.yaml`:
```yaml
default: [display]
families:
  r36s: [display]
  eeclone: [display, gamepad, sound, keys]
```
Keyed by family id (not mainline target) because community-constructed families
have no target. At least one feature is always required.
*Alternative:* hard-code defaults (rejected; the spec requires data-only changes).

### D5. Knowledge gate = curated md5s union feedback labels
Known = md5 in the curated set (manifest references and variants) or md5 present
in `community_labels`. The variant md5s come from the manifest; the reference md5
is computed from the committed reference file (content-derived, not the filename
prefix) and cached. This is fully offline and rebuild-free.
*Alternative:* snapshot md5s into the catalog at bootstrap (rejected; the user
chose the committed curated set plus feedback labels, which need no snapshot).

### D6. Runtime labels go to a separate directory
`POST /r/<md5>/label` writes `var/labels/<md5>-<timestamp>` in the exact
feedback format (`dev:` line). `catalog.parse_feedback_labels` is extended to
read `config.LABELS_DIR` in addition to `config.FEEDBACK_DIR`, so the next build
picks the name up. Runtime data stays out of the tracked tree.
*Alternative:* write into `dtb_feedback/` (rejected; pollutes committed files).

### D7. Session is a plain server-issued cookie
On every successful `/identify`, set `dtbid_session=<uuid4>` in the response
(replacing any previous value). Overlay generation requires the cookie to be
present and well-formed. The id only needs to correlate log lines, so it is not
a security boundary.
*Alternative:* a signed Flask session (more configuration for no added value here).

### D8. Tuning options travel in the query string
The download/generation endpoint is
`GET /r/<md5>/overlay.dtbo?features=<csv>&opts=<csv>`; it logs, optionally caches,
and returns the binary as `mipi-panel.dtbo`. The query is built with literal
commas (`features=display,gamepad&opts=LSyi,RSyi`), not percent-encoded, since
the tokens are alphanumeric and the readable form is easier to eyeball in logs.
Symptoms are UI inputs, not
actions: each is a checkbox sourced from a `SYMPTOMS` table in `overlay.py`
(`{id, label, feature, flag?, options?}`), and a symptom with several fixes
reveals its options. Selecting a symptom only updates the constructed tuning and
the tuning string shown next to the generate control; the overlay is requested
only when the user triggers that control, which sits below the symptom list.
*Alternative:* POST body (the user asked for URL options); symptoms as buttons
that download immediately (rejected: the user wants an explicit second click).

### D9. One structured log line per generation
`app.logger.info("dtbo session=%s md5=%s family=%s features=%s opts=%s result=%s ...")`.
The last line for a session is the assumed-good option set. No file or DB sink.
*Alternative:* an append-only file or store table (adds storage to manage).

### D10. Committed golden fixtures for parity
Run the legacy generator once (its pyfdt source is pure-Python and runnable under
the project interpreter) to emit `.dtbo` fixtures, commit them, and assert the
ported generator reproduces them for the curated eeclone DTBs.
*Alternative:* vendor `rocknix_dtbo.py` into `tests/` with a `sys.modules["fdt"]`
shim (heavier, semi-tautological, and keeps a second copy of the code).

## Risks / Trade-offs

- **Byte-parity is only provable for sets the legacy generator can express** ->
  parity tests use all-features sets; feature-off behavior is covered by
  dedicated generation tests, and byte-equality is scoped in the spec.
- **Reference md5 is not a manifest field** -> derive it from committed file
  content (cached); never rely on the filename prefix.
- **Runtime labels live under gitignored `var/`** -> a `var/` wipe loses them;
  documented, and the feedback format makes later promotion manual and safe.
- **`GET` with side effects (logging, optional cache write)** -> keep the handler
  idempotent; generation is deterministic for a given DTB and option set.
- **Unknown gate can withhold generation from a visually-matchable DTB** ->
  accepted by the product stance; the user is prompted to name it, which is the
  intended data-collection path.
- **Generation cost on a public endpoint** -> bounded by the existing upload size
  limit and by generation being CPU-only over an already-parsed DTB.

## Migration Plan

Additive change: new module, routes, template block, and data file. No schema
migration. `var/labels` and any overlay cache are created on demand and live
under the gitignored `var/`. Rollback is removing the routes, module, and UI
block; no stored data needs reverting.

## Open Questions

- The exact three parity option sets (e.g. `[]`, `["HPi"]`,
  `["JPmm","LSi","RSi"]`) can be fixed during implementation; any all-features
  set is valid.
- Whether to cache generated overlays under `var/overlays/` is a performance
  choice that does not affect behavior.
