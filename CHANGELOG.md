# Changelog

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
