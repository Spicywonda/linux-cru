<div align="center">
  <img src="assets/lcru.svg" width="112" alt="LCRU icon">
  <h1>Linux CRU 2.1.0</h1>
  <p><strong>Linux Custom Resolution Utility</strong></p>
  <p>Edit the display modes your monitor reports and load a custom EDID at boot on Linux.</p>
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

## Install and run

Install the published [2.1.0 release](https://github.com/Spicywonda/linux-cru/releases/tag/v2.1.0) in a virtual environment with Python 3.10 or newer. Run the editor as your normal user. The installer requests administrator access through Polkit when you apply an override.

```bash
python3 -m venv ~/.venvs/linux-cru
~/.venvs/linux-cru/bin/python -m pip install https://github.com/Spicywonda/linux-cru/releases/download/v2.1.0/linux_cru-2.1.0-py3-none-any.whl
~/.venvs/linux-cru/bin/lcru
```

For development, clone this repository, create a virtual environment and run `python -m pip install -e .` from the checkout. On macOS, the editor opens with demo connectors for editing files and previewing the installer.

## What runs automatically on Arch?

With `mkinitcpio` and its configuration present, **Apply System-wide** installs the EDID firmware, creates a drop-in and runs `mkinitcpio -P`. Read the final installer message before rebooting. The remaining step depends on how you boot Arch.

| Arch boot setup | What happens after the initramfs rebuild |
|---|---|
| systemd-boot with a recognized Type 1 entry | LCRU backs up the selected `.conf` file and adds the kernel parameters to its explicit `options` line. Once the installer confirms success, reboot to try the override. |
| GRUB | Copy the parameters shown by LCRU into `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub`, keeping your existing options. Regenerate the active GRUB configuration. For the standard Arch path, run `sudo grub-mkconfig -o /boot/grub/grub.cfg`. |
| Unified kernel image (UKI) or Limine | Add the displayed parameters to the kernel command line for that image or entry. Rebuild the UKI with the tool that manages it. |

## Other initramfs setups

The installer checks for builders in this order. On systems with several builders installed, review the generated script to make sure its first match is the one your system uses.

| Builder | Change made by the installer |
|---|---|
| mkinitcpio | Writes a drop-in and rebuilds the presets. |
| initramfs-tools | Installs a firmware hook and runs `update-initramfs -u -k all`. |
| dracut | Adds the firmware paths to a drop-in and regenerates the images. |
| Booster | Updates `extra_files` in `/etc/booster.yaml` and runs the regeneration helper. |

For declarative or immutable systems, export the EDID and include it through the distribution’s native configuration.

## Basic workflow

1. Check the selected display, for example `card0 · DP-1`. Use **Rescan** after connecting a monitor.
2. Before editing, use **Export** to save the original EDID.
3. Add or edit a timing. Export the edited file under a different name if you want to keep a copy.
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
cat /proc/cmdline
sudo dmesg | grep -iE 'edid|firmware'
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
3. restore the previous firmware from its `.lcru-backup` if present, or remove the affected LCRU firmware file. Keep shared hooks and drop-ins while other overrides use them. For Booster, remove the corresponding `extra_files` item;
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

All 28 release tests passed on macOS, including simulated boot configuration and offscreen Qt tests. A physical Arch Linux reboot is still unverified.

The suite covers EDID checksums and round trips, unknown descriptor preservation, CTA
capacity and flags, CVT reference modelines, interlaced modes, input validation, the
portable installer, and an offscreen Qt smoke test when PySide6 is installed. The
project metadata supports Python 3.10 through current Python releases.

Project layout:

```text
app.py                 Application entry point
edid_parser.py         Validated EDID/CTA codec
timing_calculator.py   CVT timing algorithms
boot_config.py         GRUB and systemd-boot entry configuration
system_utils.py        DRM detection and portable installer generation
ui/                    PySide6 interface
tests/                 Unit and offscreen UI tests
```

## License

MIT — see [LICENSE](LICENSE).

LCRU is an independent Linux project and is not affiliated with ToastyX or the Windows
Custom Resolution Utility.
