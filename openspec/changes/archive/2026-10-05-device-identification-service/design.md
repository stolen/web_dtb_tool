## Context

See `proposal.md` for motivation. This design covers the first vertical slice: a server-side service that fingerprints an uploaded stock DTB, matches it against a reference catalog, and reports the closest device plus evidence. The relevant current state:

- `../dtspretty` parses DTB/DTB-derived DTS and restores phandles and constants into readable DTS using YAML rule maps (`rk.yaml`, `base.yaml`).
- `../overlay_server` parses a stock DTB with the in-tree `fdt` library and already extracts the panel description, reset GPIO, power supply, joypad, and ADC-key facts to synthesize an overlay (`overlay_server.py:70`, `rocknix_dtbo.py:306`).
- `user_dtbs/` holds 895 stock DTBs named `<md5>-<original name>`. `dtb_feedback/` holds 141 reports named `<md5>-<timestamp>` whose text carries a human-provided device name.
- Mainline RK3326 sources live in `rocknix-devices/RK3326/linux/dts/rockchip/` (~15 device trees plus shared `.dtsi`).
- Observations driving the design: 385/895 DTBs share one generic vendor `compatible`; panel is the strongest discriminator; names and fingerprints map many-to-many; `dtb_feedback` labels are noisy but useful; the corpus over-represents problem/clone devices.

## Goals / Non-Goals

**Goals:**
- One server-side, content-addressed store for every uploaded DTB and its fingerprint.
- One normalized fingerprint model that is comparable across stock DTBs.
- A reference catalog combining authoritative mainline profiles with community name vocabulary.
- Ranked "closest device + evidence" output with a confidence indication.
- A readable decoded DTS attached to each result.

**Non-Goals:**
- No binary clone/original verdict as ground truth.
- No change to `overlay_server` or `dtspretty` behavior.
- No browser-side DTB parsing in this change.
- No support beyond RK3326 in the first slice, though the fingerprint and catalog stay SoC-agnostic.
- No attempt to make the corpus a statistically neutral sample.

## Decisions

### Server-side Python service reusing the existing parsing stack
The service is server-side in Python, consistent with `overlay_server`, and reuses the in-tree `fdt` library and `dtspretty` for readable output.
- Why: the corpus and reference data are fixed inputs that must be fingerprinted once; users also upload new DTBs that must be stored, which favors a server. The parsing code and rules already exist.
- Alternatives rejected: fully static/browser-side parsing (adds a JS/WASM FDT parser and cannot durably receive uploads); a second independent parser (duplicates the panel/joypad logic and risks divergence).

### Two-tier reference model: mainline profiles (A) and community vocabulary (C)
Mainline device trees produce authoritative profiles with actionable names. `dtb_feedback` produces a per-fingerprint multiset of community names for description.
- Why: mainline names are few and reliable but do not cover community names like `RX6H`, `D28S`, `U8`; community labels are rich but noisy and non-authoritative. Keeping them separate preserves both.
- Consequence: results always report a closest supported mainline target and a descriptive community match.

### Fingerprint is a fixed schema of discriminating features
The fingerprint records panel (controller, reset controller/pin/polarity, lanes, format, init-sequence identity, timings), joypad (driver compatible, ADC topology, inversion), audio (codec, amplifier control, headphone detection), key handling (ADC vs GPIO), memory, wireless, and low-weight root strings. Absent features are explicit.
- Why: panel plus joypad plus audio separate the mainline vocabulary and most corpus clusters; root strings do not (385 share one string).
- Alternative rejected: raw structural tree diff as primary identity (catches everything but is noisy, unexplainable, and hard to present as evidence).

### Matching by weighted feature similarity with separate corpus and mainline passes
Score a query against reference entries as a weighted sum of matching features divided by applicable weight; root strings carry near-zero weight. Corpus entries are compared on the full fingerprint (including init-sequence identity) to find panel-revision neighbors; mainline profiles are compared on the subset of features present on both sides.
- Why: init-sequence identity exists on the stock side but not in mainline in-tree drivers, so a single comparison space would either hide stock detail or compare against missing data.
- Confidence is derived from the top score and the margin to the runner-up; the system always returns top-N.
- Alternative rejected: ML/embedding classification (needs labeled data at a scale we do not have yet; the curated+weighted approach is explainable and tunable).

### Mainline profiles are a small versioned catalog, not compiled from dts
Mainline profiles are maintained as a small reviewed catalog file (one entry per mainline device tree) rather than compiled from the `.dts` at runtime.
- Why: compiling mainline dts needs the kernel include tree, and mainline panel init sequences live in kernel drivers or `panel_description` strings, so a compiled mainline DTB would not yield the same fingerprint fields as a stock DTB.
- Consequence: ~15 entries need light review; this is a bounded, one-time cost.

### Content-addressed storage with an index
DTBs are stored by md5 content identity on the filesystem; fingerprints and label associations live in an index (SQLite or equivalent embedded store).
- Why: md5 identity deduplicates repeated uploads (the corpus already contains many identical files under different names) and gives stable, shareable result URLs. Duplicate content is stored once.
- Validation (valid DTB, size limit) happens before any write.

### Evidence is a feature diff plus readable DTS
Evidence lists matching and differing fingerprint fields between query and top match, and a decoded, reference-resolved DTS is generated with `dtspretty` (`-r rk.yaml`).
- Why: the diff explains the match; the readable DTS satisfies the "explore the technology" goal.

## Risks / Trade-offs

- [Community labels are noisy and the same md5 can carry conflicting names] -> Keep labels as a per-fingerprint multiset with counts; never promote a single community label to ground truth; mainline remains the labeled reference.
- [Corpus is biased toward failing/clone devices because uploads happen when the generic image fails] -> Present corpus neighbors as "devices like yours were uploaded", not as market distribution; do not draw prevalence conclusions.
- [Feature extraction may miss joypad nodes with unusual names or shapes] -> Treat absent features as explicit and add regression fixtures from the corpus; capture `play_joystick`, `adc-keys`, and `gpio-keys` variants.
- [Mainline/stock format mismatch could make cross-tier scoring unfair] -> Compare mainline only on the shared feature subset and weight it by applicable features only.
- [Init-sequence identity is stock-only] -> Use it only for corpus-side panel-revision grouping, never as a requirement for a mainline match.
- [Overfitting to RK3326] -> Keep field names SoC-agnostic and keep the catalog keyed by SoC so other targets can be added later.

## Open Questions

- Exact feature weights and confidence thresholds: tune against the labeled feedback subset after the first build; does not change the specs or the approach.
- Frontend framework and visual design: the result contract is fixed by the specs, so the presentation stack can be chosen during implementation.
- Whether to also ingest non-RK3326 DTBs in the store immediately or only fingerprint RK3326: storage is SoC-agnostic; matching scope can widen later.
