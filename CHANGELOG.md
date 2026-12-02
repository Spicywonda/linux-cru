# Changelog

## 2.1.0 — 2026-12-02

- Automatically configure recognized Debian-family GRUB and systemd-boot entries after installing the EDID.
- Preserve original boot configuration files and report when manual setup is required.
- Rescan connectors, retain edits when the selected display is unchanged, and select a connected display with a valid EDID.
- Disable editing and installation for invalid EDIDs, and distinguish missing Linux DRM devices from macOS preview mode.
- Fix the generated Booster configuration script.

## 2.0.0 — 2026-08-01

- Rebuilt EDID and CTA serialization with strict range and checksum validation.
- Preserved chromaticity, unknown descriptors, CTA data blocks, and native timing flags.
- Corrected CVT, CVT-RB v1, CVT-RB v2, and interlaced timing calculations.
- Added safe capacity reporting instead of silently dropping CTA timings.
- Added automatic support for mkinitcpio, initramfs-tools, dracut, and Booster.
- Replaced blocking privileged execution with asynchronous Polkit output and honest errors.
- Added a modern Qt theme, clearer display identity, macOS preview mode, and a new icon.
- Added Python packaging metadata and Linux desktop integration.
- Expanded the regression suite from 4 to 21 tests.
