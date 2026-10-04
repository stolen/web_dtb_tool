## Why

Rockchip RK3326 handheld clones are a naming morass: stock DTBs carry generic vendor `compatible` strings (385 of 895 share `rockchip,rk3326-evb-lp3-v12-linux`) and inconsistent `model` labels, so users cannot tell which Rocknix build or overlay fits their unit. We already hold the raw material to fix this: a 895-DTB corpus and 141 feedback reports that pair reliable, human-provided device names with the DTB's md5. The first real job is to accept a user's DTB and say which device it is most similar to, with evidence, so initial Rocknix configuration is guided rather than guessed.

## What Changes

- Add a server-side web service that accepts an uploaded stock DTB, stores it, computes a normalized hardware fingerprint, and reports the closest known device(s) with an evidence diff and the closest supported Rocknix target.
- Extract a fingerprint from each DTB covering the features that actually distinguish these boards: DSI panel (controller, reset GPIO, lane count, format, init-sequence), joypad topology, audio amplifier/headphone wiring, key handling (ADC vs GPIO), memory, and wireless.
- Build a reference catalog from in-repo data: hand-checked profiles for the ~15 mainline RK3326 device trees (authoritative, actionable names) plus the community device-name vocabulary derived from `dtb_feedback`.
- Store every uploaded DTB and its fingerprint durably so the corpus and catalog grow with use.
- Present ranked matches as "closest device + evidence" rather than a single binary clone/original verdict, because names and fingerprints map many-to-many.
- Do not change `overlay_server` or `dtspretty` behavior; reuse their parsing approach and the in-tree `fdt` library.

## Capabilities

### New Capabilities
- `dtb-fingerprint`: parse a stock DTB into a normalized, comparable hardware fingerprint.
- `device-catalog`: build and maintain the reference set of mainline device profiles and community name labels from `rocknix-devices` and `dtb_feedback`.
- `device-identification`: rank stored/reference devices against a fingerprint and produce the evidence diff.
- `dtb-store`: accept and durably persist every uploaded DTB and its fingerprint.
- `device-lookup-web`: upload flow and result presentation of closest device and evidence.

### Modified Capabilities
<!-- None: no existing capabilities change. -->

## Impact

- New application code (server + minimal frontend) rooted in this repo; no changes to the behavior of `../overlay_server` or `../dtspretty`.
- Reuses the `fdt` library and parsing patterns from `dtspretty` and `overlay_server`; `dtspretty` may be invoked to render human-readable DTS for evidence.
- Read-only build inputs: `user_dtbs/`, `dtb_feedback/`, and `rocknix-devices/RK3326/linux/dts/rockchip/`.
- Adds server-managed storage for uploaded DTBs and fingerprints.
- `dtb_feedback` labels are user-provided and treated as community vocabulary, not authoritative truth; mainline profiles remain the labeled reference.
