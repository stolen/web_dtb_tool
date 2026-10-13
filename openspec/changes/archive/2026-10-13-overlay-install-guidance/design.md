## Context

See `proposal.md` - Why. The overlay panel in `templates/result.html` ends at
the generate control; `_overlay_context` in `dtbid/app.py` already exposes the
matched `family_id` and the feature/symptom data, so no new detection is needed.
The generated artifact is always named `mipi-panel.dtbo` regardless of the
feature set, and the user confirmed the bootloader loads only
`overlays/mipi-panel.dtbo` under that fixed name. The destination partition is
FAT with the volume label `ROCKNIX`, so the copy steps are identical on Windows,
macOS, and Linux.

## Goals / Non-Goals

**Goals:**

- Get a non-technical user from "downloaded" to "device booted" without leaving
  the page.
- Keep the recovery-mode USB route, the advanced USB-Ethernet + SSH route, and
  the concrete failure modes available to users who need them, without making
  novices read past them.

**Non-Goals:**

- Detecting the user's OS or browser to vary the steps.
- Generating different filenames per feature set or per SoC.
- Editing rocknix.org or vendoring its content; the panel links out instead.
- On-device installation automation.

## Decisions

### Static, OS-agnostic instructions

Lead with one fixed path: power off, move the SD card to a computer, open the
`ROCKNIX` drive, place the file in its `overlays` folder, eject, boot. The drive
is FAT, so no step is OS-specific. Rejected: sniffing `navigator` to branch
steps - it adds failure modes and buys nothing, since only the sweep-the-mouse
menus would differ.

### Always-present, collapsed panel opened from a distinct trigger

The guidance lives in `#overlay-card` for every known DTB, collapsed by default,
opened by a yellow trigger pinned to the top-right of the overlay section. This
serves both audiences: experts ignore it, novices can open it before or after
generating. Rejected: a post-download-only modal - it fires once, is easy to
dismiss, and is lost when the user regenerates with a different tuning.

### ASCII folder tree, optionally reinforced with CSS/HTML5

Render the destination as a monospace tree:

```
ROCKNIX/                <- the drive you open
  overlays/             <- create if missing
    mipi-panel.dtbo     <- the file you downloaded
```

Rejected: raster screenshots - none can be produced here (no Windows host), they
age, and a low-quality image is worse than text. A small CSS/HTML5 drawing of a
drive with a folder may be layered on later, but ASCII is the floor.

### Family-selected wiki deep link

`_overlay_context` derives a wiki URL from the matched bare `family_id`
(`r36s`, `eeclone`, ...). R36S and K36/EE-clone devices use different pages, so
the map is explicit rather than generic:

- `r36s` -> `https://rocknix.org/devices/unbranded/game-console-r35s-r36s/`
- `eeclone` -> `https://rocknix.org/devices/unbranded/EE-clones/`
- families without a page -> generic `https://rocknix.org/play/install/`

### Content shape

The expanded panel leads with the six steps and the folder tree, then three
collapsed disclosures:

- **My computer can't read the card / has no SD slot** - recovery-mode USB
  (device off, OTG cable, hold `Vol-` while powering on, storage appears as
  drives). Note the per-SoC data port: RK3326 uses the OTG port, others the
  charge/DC port.
- **Advanced: USB Ethernet + SSH** - plug a USB-to-Ethernet adapter into the
  data/OTG port, reach the device over SSH (user `root`, password `rocknix`),
  and drop the overlay in place from the shell (`mount -o remount,rw /flash`,
  `mkdir -p /flash/overlays`, `cp`, `sync`, `remount,ro`). One line on why: the
  bootloader reads `overlays/mipi-panel.dtbo` from the boot partition.
- **Still not working?** - the concrete failure modes: browser-renamed
  `mipi-panel (1).dtbo`, a nested `overlays/overlays/`, copied onto the wrong
  (games) partition, card pulled without ejecting, and "wrong rotation? try
  180".

### USB Ethernet + SSH is the advanced route; WiFi browse is not

A USB-to-Ethernet adapter gives a wired link to the device that works without a
functioning display or controls, and SSH over it is enough to place the file, so
this is documented as the advanced route. WiFi-browse transfers (SMB/HTTP) are
left out: configuring them is done through the device UI, which needs the very
display and controls that are frequently broken until the overlay is installed.
Rejected: omitting every network route - the USB-Ethernet path does not depend
on the device UI and serves the users who can follow shell steps.

## Risks / Trade-offs

- [Wiki URLs drift] -> Keep the map in one place, test it, and fall back to the
  generic install page when a family has no specific page.
- [ASCII tree wraps or misaligns on narrow screens] -> Render it in a monospace
  block with horizontal scroll; avoid box-drawing characters.
- [Two audiences, one panel] -> The always-collapsed default and the disclosure
  structure keep the recovery-mode, USB-Ethernet + SSH, and troubleshooting
  content from crowding the plain steps.
- [Family id naming] -> The catalog uses bare ids (`r36s`, `eeclone`); key the
  map on the same bare id already used by `overlay.default_features`.
- [Guidance implies behavior we don't control] -> The fixed-name claim rests on
  the user's confirmation that only `overlays/mipi-panel.dtbo` is loaded; state
  it as a stable fact and revisit if the bootloader behavior changes.
