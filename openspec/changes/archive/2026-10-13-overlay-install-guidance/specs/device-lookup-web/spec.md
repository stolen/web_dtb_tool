## ADDED Requirements

### Requirement: Overlay installation guidance

The result view SHALL present an installation-guidance panel inside the overlay
section for a known DTB, available before an overlay is generated, collapsed by
default, and opened by a visually distinct trigger positioned at the top-right
of the overlay section. The guidance SHALL be static and SHALL NOT vary by the
user's operating system. It SHALL lead with a plain-language path that requires
no knowledge of partitions or shells, SHALL state the exact destination
`ROCKNIX/overlays/mipi-panel.dtbo`, and SHALL state that the bootloader loads
only `overlays/mipi-panel.dtbo` under that fixed name. It SHALL render the
destination as an ASCII folder tree rather than a raster screenshot, SHALL hide
the alternate transfer methods behind disclosures, and SHALL deep-link to the
wiki page for the matched family.

#### Scenario: Panel is always present and collapsed

- **WHEN** a result for a known DTB is shown
- **THEN** the installation-guidance panel is present, collapsed, and its
  trigger sits at the top-right of the overlay section, before any generation

#### Scenario: Panel expands to the plain-language steps

- **WHEN** the user opens the installation-guidance panel
- **THEN** it shows the ordered steps to power the device off, move the SD card
  to a computer, open the `ROCKNIX` drive, place the file in `overlays`, eject,
  and boot, and no step assumes a specific operating system

#### Scenario: Exact destination and fixed filename stated

- **WHEN** the guidance panel is shown
- **THEN** it states the full destination `ROCKNIX/overlays/mipi-panel.dtbo`,
  shows that layout as an ASCII folder tree, and says the bootloader loads only
  `overlays/mipi-panel.dtbo`

#### Scenario: Alternate transfer methods are disclosed

- **WHEN** the guidance panel is shown
- **THEN** the recovery-mode/USB method, an advanced USB-Ethernet + SSH method,
  and a troubleshooting summary of common failure modes are available but
  collapsed behind disclosures rather than shown inline

#### Scenario: Wiki link selected by family

- **WHEN** the guidance panel is shown for a DTB matched to a family with a
  known wiki page
- **THEN** the guidance deep-links to that family's wiki page

#### Scenario: Distinct pages for R36S and clones

- **WHEN** the guidance panel is shown for a DTB matched to the R36S family
  versus a matched K36/EE-clone family
- **THEN** the links point to the respective R35S/R36S page and the K36/EE-clone
  page, which are different pages
