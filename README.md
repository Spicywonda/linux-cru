# LCRU — Linux Custom Resolution Utility

**LCRU (Linux Custom Resolution Utility)** is a desktop application for Linux developed in **Python 3** and **PySide6 (Qt)**. It is designed to replicate the functionality of the well-known Windows software *Custom Resolution Utility (CRU)* by ToastyX.

It allows users of **NVIDIA**, **AMD**, and **Intel** graphics cards to modify screen resolutions, calculate advanced video timings (CVT, CVT-RB, CVT-RBv2), manipulate **CTA-861 (CEA-861)** extension blocks, and force the Linux kernel to load custom EDID files at boot via Kernel Mode Setting (KMS).

---

## ⚡ Key Features

- 🖥️ **Full EDID Editing**: Read and modify 128-byte base blocks and 256-byte extension blocks.
- 📺 **TV Fix / HDMI Override**: Strip extension blocks (CTA-861/CEA-861) to disable TV-specific post-processing, forcing HDMI TVs to behave as a **pure DVI PC Monitor** (disabling limited RGB color ranges or incorrect display scaling).
- 📐 **VESA Modeline Calculator**: Built-in implementation of official VESA **CVT**, **CVT-RB (Reduced Blanking v1)**, and **CVT-RBv2** standards to automatically compute refresh rates, sync porches, and pixel clocks.
- 🐧 **Arch Linux KMS Assistant**: Automated installer wizard that patches `/etc/mkinitcpio.conf`, writes the firmware binary to `/usr/lib/firmware/edid/`, and regenerates the initial ramdisk with `mkinitcpio -P` using Polkit (`pkexec`).
- 🌐 **Multi-distro Compatibility**: Export standalone Bash installer scripts (`.sh`) and `.bin` binaries compatible with **Debian, Ubuntu, Fedora, Linux Mint, Pop!_OS, openSUSE**, and more.
- 🎨 **Modern Dark Theme**: Sleek column-based GUI with a native dark theme.

---

## 📸 Interface Preview

```
 +-------------------------------------------------------------------------+
 | Monitor / Connector: [ HDMI-A-1 (Connected)          ]  [Import] [Export]|
 +-------------------------------------------------------------------------+
 | Detailed resolutions                    | Established resolutions       |
 |  [ 1920x1080 @ 60.0Hz (148.50 MHz) ]    |  [x] 640x480 @ 60Hz           |
 |  [ 1366x768 @ 59.79Hz (85.50 MHz)  ]    |  [x] 800x600 @ 60Hz           |
 |                                         |  [ ] 1024x768 @ 75Hz          |
 | Standard resolutions                    | Extension blocks              |
 |  [ 1280x600Hz (16:9)               ]    |  [ CTA-861-G Extension ]      |
 |  [ 1440x600Hz (16:10)              ]    |  [ Strip Extension Blocks ]   |
 +-------------------------------------------------------------------------+
 | [ Apply System-wide (KMS Override)... ]                           [Exit]|
 +-------------------------------------------------------------------------+
```

---

## 🛠️ Requirements & Installation

### System Requirements
- Python 3.8+
- PySide6 (Qt for Python)
- `xxd` (typically included in `vim-common` or utility packages)

### Installation on Arch Linux / Manjaro
```bash
# Install dependencies on Arch Linux
sudo pacman -S python-pyside6 xxd

# Clone repository
git clone https://github.com/Spicywonda/linux-cru.git
cd linux-cru

# Run application
python3 app.py
```

### Installation on Ubuntu / Debian / Linux Mint
```bash
# Install dependencies
sudo apt update
sudo apt install python3-pyside6 xxd

# Clone and run
git clone https://github.com/Spicywonda/linux-cru.git
cd linux-cru
python3 app.py
```

### Installation on Fedora / RHEL
```bash
sudo dnf install python3-pyside6 xxd
git clone https://github.com/Spicywonda/linux-cru.git
cd linux-cru
python3 app.py
```

---

## 📖 Usage Guide

1. **Select Monitor**: Pick the desired video connector from the top dropdown menu (e.g., `HDMI-A-1`).
2. **Add / Edit Resolutions**:
   - In **Detailed resolutions**, click **Add...** or double-click an existing entry.
   - Choose a timing standard (**CVT-RB** is recommended for modern LCD displays).
   - Enter your target resolution and refresh rate (Hz).
3. **HDMI TV Fix (Disable TV Processing)**:
   - If connected to a TV via HDMI and experiencing color range issues or input lag, go to **Extension blocks** and click **Strip Extension Blocks (TV Fix)**.
4. **Apply Configuration**:
   - Click **Apply System-wide (KMS Override)...**.
   - Select **Apply System-wide Instantly** to write the firmware binary to `/usr/lib/firmware/edid/` and update `initramfs`.
5. **Configure Bootloader**:
   - Append the following parameter to your kernel boot command line in your bootloader (GRUB, systemd-boot, Limine):
     ```text
     drm.edid_firmware=HDMI-A-1:edid/cru_HDMI-A-1.bin video=HDMI-A-1:e
     ```
   - On **GRUB**, edit `/etc/default/grub`, add the parameter to `GRUB_CMDLINE_LINUX_DEFAULT`, and run:
     ```bash
     sudo grub-mkconfig -o /boot/grub/grub.cfg
     ```
6. **Reboot your system**.

---

## 🧪 Unit Tests

The repository includes a unit test suite to verify EDID compilation and CVT timing algorithms:

```bash
python3 tests/test_edid.py
```

---

## 📄 License

This project is licensed under the **MIT License**. See the `LICENSE` file for details.

> **⚠️ Disclaimer**: Overclocking screen refresh rates or applying custom timings beyond manufacturer specifications can result in blank screens ("Out of Range"). Use this utility at your own risk.
