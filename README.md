<div align="center">
  <img src="assets/lcru.svg" width="112" alt="LCRU icon">
  <h1>LCRU 2</h1>
  <p><strong>Linux Custom Resolution Utility</strong></p>
  <p>A careful EDID editor and KMS override assistant for modern Linux desktops.</p>
</div>

> [!WARNING]
> A display can reject an unsupported timing and remain blank until the override is
> removed. Keep a known-good boot entry or recovery medium available. LCRU validates
> the file format, but it cannot know the electrical limits of every display.

## What LCRU does

LCRU reads the EDID exposed by Linux DRM, lets you edit its supported modes, and can
prepare a kernel EDID firmware override that works on both X11 and Wayland. Version 2
focuses on lossless editing, explicit validation, and transparent system changes.

- Edit base-block detailed, standard, and established timings.
- Calculate VESA CVT, CVT-RB v1, and CVT-RB v2 modelines.
- Edit CTA-861 capabilities and detailed timings without discarding unknown data blocks.
- Preserve chromaticity, unsupported descriptors, native CTA flags, and raw extensions.
- Import and export validated `.bin`, `.edid`, and `.dat` files.
- Remove CTA extensions when a deliberate DVI-style base EDID is wanted.
- Install overrides through Polkit or export a standalone installer for another machine.
- Preview and edit on macOS; privileged installation remains Linux-only.

## Distribution support

The generated installer detects the active initramfs builder instead of guessing from
the distribution name.

| Linux family | Examples | Automatic path |
|---|---|---|
| Arch | Arch, Manjaro, EndeavourOS, CachyOS | `mkinitcpio` drop-in |
| Debian | Debian, Ubuntu, Mint, Pop!_OS, elementary, Kali, Zorin | `initramfs-tools` hook |
| Fedora / RHEL | Fedora Workstation, Nobara, RHEL, Rocky, AlmaLinux | `dracut` drop-in |
| openSUSE | Tumbleweed, Leap | `dracut` drop-in |
| Booster systems | Arch installations using Booster | `booster.yaml` + official regeneration helper |

Traditional installations using one of those builders are supported automatically.
Other KMS-capable distributions can use **Export EDID** and follow their initramfs
documentation. Declarative or immutable systems such as NixOS, Fedora Silverblue,
Kinoite, SteamOS, and Vanilla OS should use their native configuration/overlay mechanism;
LCRU intentionally does not attempt to bypass a read-only system image.

The implementation follows the current guidance for
[mkinitcpio](https://wiki.archlinux.org/title/Mkinitcpio),
[initramfs-tools](https://manpages.debian.org/trixie/initramfs-tools/update-initramfs.8.en.html),
[dracut](https://man7.org/linux/man-pages/man8/dracut.8.html), and
[Booster](https://man.archlinux.org/man/booster.1).

## Install and run

Python 3.10 or newer is required. A virtual environment is the most consistent option
across distributions:

```bash
git clone https://github.com/Spicywonda/linux-cru.git
cd linux-cru
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
lcru
```

If your distribution already provides PySide6, you may instead install it with the
system package manager and run:

```bash
python3 app.py
```

On macOS, the same virtual-environment installation launches the editor with demo
connectors. System installation is disabled because KMS overrides are a Linux feature.

## Basic workflow

1. Select a connected DRM port such as `card0 · DP-1`.
2. Add or edit a detailed timing. CVT-RB v1 is a good starting point for many LCDs.
3. Export the result as a backup before applying it.
4. Select **Apply system-wide** and review the generated script.
5. Run the automatic Polkit installation or save the portable script.
6. Check the installation result. If manual boot configuration is required, add the displayed parameter.
7. Keep a fallback boot entry, reboot, and verify the kernel log.

Example parameter:

```text
drm.edid_firmware=DP-1:edid/lcru_DP-1_card0.bin video=DP-1:e
```

Verify after reboot:

```bash
dmesg | grep -iE 'edid|firmware'
```

## Bootloader notes

After the initramfs rebuild, the installer attempts to configure the active boot entry.

- **Debian-family GRUB** uses a dedicated `/etc/default/grub.d/99-lcru-edid.cfg` file. LCRU generates a temporary configuration and checks for the current kernel and requested options before replacing `/boot/grub/grub.cfg`. It saves the original as `grub.cfg.lcru-backup`.
- **systemd-boot** updates the selected Type 1 entry when the EFI variables identify it and its file contains a Linux kernel and one explicit options line. Its original is saved alongside it with the suffix `.conf.lcru-backup`.
- **Manual configuration** is needed for conflicting parameters, unrecognized boot setups, and unsupported entry formats. In this case the portable installer prints the parameter and exits with status 3 after preparing the firmware. For GRUB, append the parameter to the default kernel options and regenerate the configuration. For systemd-boot, append it to the appropriate entry’s options.

- **Limine:** append it to the kernel command line for the selected entry.
- **UKI:** rebuild the unified kernel image using the tool that owns it after updating
  its kernel command-line configuration.

## Exactly what the installer changes

The standalone script is always visible before execution. It:

1. validates its embedded EDID and writes it under `/usr/lib/firmware/edid/`;
2. saves the previous same-named firmware as `.lcru-backup` once;
3. creates one LCRU-owned hook or drop-in for the detected initramfs builder;
4. rebuilds all applicable initramfs images;
5. exits with an error if no supported builder is available.

The final result indicates whether the boot entry is ready or needs manual configuration.
Restart the computer when ready to test the selected display.

## Recovery

If the display is blank after reboot:

1. boot the fallback entry without `drm.edid_firmware=...`;
2. for automatic GRUB installs, remove the LCRU drop-in and run `update-grub`. For systemd-boot, remove the two added options or restore the saved entry. For a manual install, remove the options from your boot configuration;
3. remove the matching file from `/usr/lib/firmware/edid/` and the LCRU-owned builder
   hook/drop-in;
4. rebuild the initramfs again.

Moving a monitor to a different physical port while a port-specific override is active
can apply the wrong capabilities to another display. Reconnect it to the original port
or remove the override before changing cabling.

## Format limits

LCRU currently writes EDID 1.x detailed timing descriptors and CTA-861 extensions.
Those descriptors are limited to 4095 active pixels/lines per encoded field and a
655.35 MHz pixel clock. DisplayID timings are not yet implemented. Values outside the
representable range are rejected rather than truncated.

The **Strip CTA extensions** action removes audio, HDR metadata, TV video modes, YCbCr
capabilities, and every other extension feature. It is intentionally destructive and
should only be used when a base-only EDID is the desired result.

## Development and tests

```bash
python3 -m unittest discover -s tests -v
```

The suite covers EDID checksums and round trips, unknown descriptor preservation, CTA
capacity and flags, CVT reference modelines, interlaced modes, input validation, the
portable installer, and an offscreen Qt smoke test when PySide6 is installed. The
project metadata supports Python 3.10 through current Python releases.

Project layout:

```text
app.py                 Application entry point
edid_parser.py         Validated EDID/CTA codec
timing_calculator.py   CVT timing algorithms
system_utils.py        DRM detection and portable installer generation
ui/                    PySide6 interface
tests/                 Unit and offscreen UI tests
```

## License

MIT — see [LICENSE](LICENSE).

LCRU is an independent Linux project and is not affiliated with ToastyX or the Windows
Custom Resolution Utility.
