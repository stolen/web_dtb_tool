## 1. Scaffolding and integration

- [x] 1.1 Create the service module layout in this repo and verify the app starts and serves a placeholder page
- [x] 1.2 Add runtime dependencies (HTTP framework, DTB parsing, YAML) and verify they install and import cleanly
- [x] 1.3 Wire in the in-tree `fdt` parser and dtspretty rule file (`rk.yaml`) via configurable paths, and verify a sample DTB from `user_dtbs/` parses

## 2. Fingerprint extraction

- [x] 2.1 Implement panel extraction (controller, reset controller/pin/polarity, lanes, format, init-sequence identity, timings) and verify against a fixture DTB
- [x] 2.2 Implement joypad topology extraction (driver compatible, single/dual ADC, invert flags, adc-keys vs gpio-keys) and verify fixtures covering each variant
- [x] 2.3 Implement audio and wireless extraction (codec, amplifier control, headphone detection/polarity, wifi) and verify against a fixture
- [x] 2.4 Implement memory and low-weight root identity (compatible, model) and verify the fields appear for a fixture
- [x] 2.5 Represent absent features explicitly and verify a test distinguishes "not present" from "not extracted"
- [x] 2.6 Verify fingerprint extraction is deterministic for identical input

## 3. Reference catalog

- [x] 3.1 Define the catalog schema (mainline profiles + per-fingerprint community label multiset) and verify it serializes and loads
- [x] 3.2 Author reviewed profiles for the mainline RK3326 device trees and verify each points at an existing source path
- [x] 3.3 Build community labels from `dtb_feedback` by linking md5 prefixes, and verify all linked DTBs and name variants are captured with counts
- [x] 3.4 Skip or flag empty/junk labels and verify the build still completes
- [x] 3.5 Verify the catalog build is reproducible, reports counts, and requires no network access

## 4. Content-addressed store

- [x] 4.1 Implement the content-addressed store with an index and verify an uploaded DTB round-trips (store then retrieve)
- [x] 4.2 Verify duplicate uploads of identical content reuse the existing identity and store no duplicate
- [x] 4.3 Verify invalid or oversized uploads are rejected before anything is persisted
- [x] 4.4 Verify stored DTBs and fingerprints survive a service restart

## 5. Matching and evidence

- [x] 5.1 Implement weighted feature similarity and verify ranking against the labeled feedback subset
- [x] 5.2 Separate the corpus pass (full fingerprint) from the mainline pass (shared-feature subset) and verify mainline scoring uses only shared features
- [x] 5.3 Generate the evidence diff and verify matching and differing features are listed for a top match
- [x] 5.4 Implement confidence and top-N output and verify a dissimilar query returns nearest neighbors with low confidence
- [x] 5.5 Verify matching is deterministic for the same query and catalog
- [x] 5.6 Generate a readable, reference-resolved DTS via dtspretty and verify it is produced for a sample DTB

## 6. Web interface

- [x] 6.1 Build the DTB upload form and verify submission reaches identification
- [x] 6.2 Build the result view showing closest device, closest supported mainline target, and evidence, and verify it renders for a sample
- [x] 6.3 Expose the readable decoded DTS in the result view and verify it is viewable
- [x] 6.4 Verify invalid uploads show a clear message and no internal details
- [x] 6.5 Verify a result is retrievable by content identity without re-upload and without an account
- [x] 6.6 Add the storage disclosure to the upload flow and verify it is shown

## 7. Bootstrap and end-to-end validation

- [x] 7.1 Precompute fingerprints for the `user_dtbs/` corpus and verify all files are processed with parse failures reported
- [x] 7.2 End-to-end: identify a DTB that appears in `dtb_feedback` and verify its expected device name appears among the top matches
- [x] 7.3 Run the project's lint, typecheck, and test commands and verify they pass
- [x] 7.4 Document how to build the catalog, run the service, and add a new device profile
