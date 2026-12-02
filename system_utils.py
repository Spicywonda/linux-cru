"""Linux connector discovery and safe initramfs installer generation."""

from __future__ import annotations

import base64
import glob
import inspect
import os
import platform
import re
import shutil

import boot_config

CONNECTOR_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def get_clean_connector_name(path_name: str) -> str:
    match = re.match(r"^(card\d+)-(.+)$", path_name)
    return match.group(2) if match else path_name


def get_card_name(path_name: str) -> str:
    match = re.match(r"^(card\d+)-", path_name)
    return match.group(1) if match else "card?"


def detect_monitors() -> list[dict]:
    """Return DRM connectors without collapsing same-named ports on two GPUs."""

    drm_path = "/sys/class/drm"
    if platform.system() != "Linux":
        return get_mock_monitors()
    if not os.path.isdir(drm_path):
        return []

    monitors: list[dict] = []
    for path in sorted(glob.glob(os.path.join(drm_path, "card*-*"))):
        directory = os.path.basename(path)
        connector = get_clean_connector_name(directory)
        if not CONNECTOR_RE.fullmatch(connector):
            continue

        connected = False
        try:
            with open(os.path.join(path, "status"), encoding="utf-8") as handle:
                connected = handle.read().strip() == "connected"
        except (FileNotFoundError, PermissionError, OSError):
            pass

        edid_bytes = b""
        try:
            with open(os.path.join(path, "edid"), "rb") as handle:
                edid_bytes = handle.read()
        except (FileNotFoundError, PermissionError, OSError):
            pass

        if connected or edid_bytes:
            card = get_card_name(directory)
            monitors.append(
                {
                    "connector": connector,
                    "card": card,
                    "display_name": f"{card} · {connector}",
                    "sys_path": path,
                    "connected": connected,
                    "edid_bytes": edid_bytes,
                }
            )
    return monitors


def get_mock_monitors() -> list[dict]:
    """Development fixtures shown only outside Linux (for example on macOS)."""

    from edid_parser import EDID

    default_bytes = EDID().compile()
    return [
        {
            "connector": "HDMI-A-1",
            "card": "demo",
            "display_name": "Demo · HDMI-A-1",
            "sys_path": "",
            "connected": True,
            "edid_bytes": default_bytes,
            "mock": True,
        },
        {
            "connector": "DP-1",
            "card": "demo",
            "display_name": "Demo · DP-1",
            "sys_path": "",
            "connected": True,
            "edid_bytes": default_bytes,
            "mock": True,
        },
    ]


def read_os_release(path: str = "/etc/os-release") -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                values[key] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def detect_initramfs_tool() -> tuple[str, str]:
    """Return a user-facing platform and initramfs builder description."""

    if platform.system() != "Linux":
        return platform.system(), "Preview only — apply on Linux"
    release = read_os_release()
    distro = release.get("PRETTY_NAME") or release.get("NAME") or "Linux"
    if os.path.isfile("/etc/mkinitcpio.conf") and shutil.which("mkinitcpio"):
        tool = "mkinitcpio"
    elif shutil.which("update-initramfs"):
        tool = "initramfs-tools"
    elif shutil.which("dracut"):
        tool = "dracut"
    elif shutil.which("booster"):
        tool = "booster"
    else:
        tool = "No supported initramfs builder detected"
    return distro, tool


def get_boot_parameter(connector: str, firmware_filename: str | None = None) -> str:
    if not CONNECTOR_RE.fullmatch(connector):
        raise ValueError(f"unsafe DRM connector name: {connector!r}")
    filename = firmware_filename or f"lcru_{connector}.bin"
    if not CONNECTOR_RE.fullmatch(filename):
        raise ValueError(f"unsafe firmware filename: {filename!r}")
    return f"drm.edid_firmware={connector}:edid/{filename} video={connector}:e"


def _validate_edid_bytes(edid_bytes: bytes) -> None:
    if not edid_bytes or len(edid_bytes) % 128:
        raise ValueError("EDID data must contain one or more complete 128-byte blocks")
    declared_size = (edid_bytes[126] + 1) * 128
    if len(edid_bytes) != declared_size:
        raise ValueError(
            f"EDID extension count requires {declared_size} bytes, got {len(edid_bytes)}"
        )
    for index in range(0, len(edid_bytes), 128):
        if sum(edid_bytes[index : index + 128]) & 0xFF:
            raise ValueError(f"EDID block {index // 128} has an invalid checksum")


def generate_apply_script(connector: str, edid_bytes: bytes, card: str = "") -> str:
    """Build a standalone, reviewable installer for major Linux initramfs tools.

    Supported paths are mkinitcpio (Arch/Manjaro/EndeavourOS), initramfs-tools
    (Debian/Ubuntu/Mint/Pop!_OS), dracut (Fedora/RHEL/openSUSE and derivatives),
    and booster. The script returns a non-zero status instead of reporting a false
    success when no supported builder is available.
    """

    if not CONNECTOR_RE.fullmatch(connector):
        raise ValueError(f"unsafe DRM connector name: {connector!r}")
    _validate_edid_bytes(edid_bytes)
    if card and not CONNECTOR_RE.fullmatch(card):
        raise ValueError("Invalid DRM card identifier")
    suffix = f"_{card}" if card else ""
    filename = f"lcru_{connector}{suffix}.bin"
    firmware_path = f"/usr/lib/firmware/edid/{filename}"
    encoded = base64.b64encode(edid_bytes).decode("ascii")
    boot_parameter = get_boot_parameter(connector, filename)

    return f"""#!/bin/sh
# LCRU 2 — portable EDID override installer
# Connector: {connector}
# Generated for: {card or "detected DRM device"}

set -eu
umask 022

FIRMWARE_DIR='/usr/lib/firmware/edid'
FIRMWARE_PATH='{firmware_path}'
EDID_BASE64='{encoded}'
BOOT_PARAMETER='{boot_parameter}'

log() {{ printf '%s\n' "[LCRU] $*"; }}
fail() {{ printf '%s\n' "[LCRU] ERROR: $*" >&2; exit 1; }}

[ "$(id -u)" -eq 0 ] || fail 'Run this installer as root (sudo or pkexec).'
[ "$(uname -s)" = Linux ] || fail 'This installer requires Linux.'
command -v flock >/dev/null 2>&1 || fail 'Install util-linux (flock) before continuing.'
exec 9>/run/lcru-install.lock
flock -n 9 || fail 'Another LCRU installation is running.'
command -v base64 >/dev/null 2>&1 || fail 'The base64 utility is required.'
command -v install >/dev/null 2>&1 || fail 'The install utility is required.'

log 'Validating and installing the EDID firmware...'
mkdir -p "$FIRMWARE_DIR"
TEMP_EDID="$(mktemp "$FIRMWARE_DIR/.lcru-edid.XXXXXX")"
cleanup() {{ rm -f "$TEMP_EDID"; }}
trap cleanup EXIT HUP INT TERM
printf '%s' "$EDID_BASE64" | base64 -d > "$TEMP_EDID" || fail 'Could not decode EDID data.'
[ "$(wc -c < "$TEMP_EDID" | tr -d ' ')" -ge 128 ] || fail 'Decoded EDID is incomplete.'
if [ -e "$FIRMWARE_PATH" ] && [ ! -e "$FIRMWARE_PATH.lcru-backup" ]; then
    cp -p "$FIRMWARE_PATH" "$FIRMWARE_PATH.lcru-backup"
fi
install -m 0644 "$TEMP_EDID" "$FIRMWARE_PATH"

BUILDER=''
if [ -f /etc/mkinitcpio.conf ] && command -v mkinitcpio >/dev/null 2>&1; then
    BUILDER='mkinitcpio'
    log 'Configuring mkinitcpio...'
    mkdir -p /etc/mkinitcpio.conf.d
    printf '%s\n' \
        '# Managed by LCRU — include every LCRU EDID override.' \
        'FILES+=(/usr/lib/firmware/edid/lcru_*.bin)' \
        > /etc/mkinitcpio.conf.d/90-lcru-edid.conf
    mkinitcpio -P
elif command -v update-initramfs >/dev/null 2>&1; then
    BUILDER='initramfs-tools'
    log 'Configuring initramfs-tools...'
    mkdir -p /etc/initramfs-tools/hooks
    cat > /etc/initramfs-tools/hooks/lcru-edid <<'LCRU_HOOK'
#!/bin/sh
set -e
PREREQ=""
prereqs() {{ printf '%s\n' "$PREREQ"; }}
case "${{1:-}}" in prereqs) prereqs; exit 0;; esac
. /usr/share/initramfs-tools/hook-functions
for firmware in /usr/lib/firmware/edid/lcru_*.bin; do
    [ -e "$firmware" ] || continue
    copy_file firmware "$firmware"
done
LCRU_HOOK
    chmod 0755 /etc/initramfs-tools/hooks/lcru-edid
    update-initramfs -u -k all
elif command -v dracut >/dev/null 2>&1; then
    BUILDER='dracut'
    log 'Configuring dracut...'
    mkdir -p /etc/dracut.conf.d
    DRACUT_ITEMS=''
    for firmware in /usr/lib/firmware/edid/lcru_*.bin; do
        [ -e "$firmware" ] || continue
        DRACUT_ITEMS="$DRACUT_ITEMS $firmware"
    done
    printf 'install_items+="%s "\n' "$DRACUT_ITEMS" > /etc/dracut.conf.d/90-lcru-edid.conf
    dracut --regenerate-all --force
elif command -v booster >/dev/null 2>&1; then
    BUILDER='booster'
    log 'Configuring booster...'
    [ -e /etc/booster.yaml ] || : > /etc/booster.yaml
    [ -e /etc/booster.yaml.lcru-backup ] || cp -p /etc/booster.yaml /etc/booster.yaml.lcru-backup
    python3 - "$FIRMWARE_PATH" <<'LCRU_PY'
import pathlib
import sys

path = pathlib.Path('/etc/booster.yaml')
firmware = sys.argv[1]
lines = path.read_text(encoding='utf-8').splitlines()
for index, line in enumerate(lines):
    if line.strip().startswith('extra_files:'):
        prefix, value = line.split(':', 1)
        items = [item.strip() for item in value.split(',') if item.strip()]
        if firmware not in items:
            items.append(firmware)
        lines[index] = prefix + ': ' + ','.join(items)
        break
else:
    lines.append('extra_files: ' + firmware)
path.write_text('\\n'.join(lines) + '\\n', encoding='utf-8')
LCRU_PY
    if [ -x /usr/lib/booster/regenerate_images ]; then
        /usr/lib/booster/regenerate_images
    else
        fail 'Booster is installed but /usr/lib/booster/regenerate_images is unavailable.'
    fi
else
    fail 'No supported initramfs builder found (mkinitcpio, initramfs-tools, ' \
         'dracut, or booster). Firmware was installed, but initramfs was not changed.'
fi

trap - EXIT HUP INT TERM
cleanup
log "Success: rebuilt initramfs with $BUILDER."
if command -v python3 >/dev/null 2>&1; then
    status=0
    python3 - "$BOOT_PARAMETER" <<'LCRU_BOOT' || status=$?
{inspect.getsource(boot_config)}
LCRU_BOOT
    case "$status" in
        0) log 'Boot configuration ready. Reboot to test the override.'; exit 0 ;;
        3) : ;;
        *) fail 'Boot configuration failed. Review the output before rebooting.' ;;
    esac
fi
log 'Manual boot configuration required. Add this parameter before rebooting:'
printf '%s\n' "$BOOT_PARAMETER"
exit 3
"""
