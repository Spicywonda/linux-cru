"""Boot configuration helper embedded in the standalone installer."""

import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path


def atomic_write(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fchmod(handle.fileno(), mode)
            os.fsync(handle.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def merged_options(options, parameter):
    tokens = options.split()
    additions = []
    firmware, video = parameter.split()
    connector = video.split(":")[0] + ":"
    for token in tokens:
        if (token.startswith(("drm.edid_firmware=", "drm_kms_helper.edid_firmware=", connector))
                and token not in (firmware, video)):
            return None
    for token in (firmware, video):
        if token not in tokens:
            additions.append(token)
    return (options + " " + " ".join(additions)).strip()


def configure_entry(entry, parameter):
    if entry.is_symlink() or not entry.is_file():
        return False
    original = entry.read_bytes()
    text = original.decode("utf-8")
    if not re.search(r"^linux[ \t]+/", text, re.M | re.I):
        return False
    options = list(re.finditer(r"^options[ \t]+([^\r\n]*)", text, re.M | re.I))
    if len(options) != 1 or "$" in options[0][1]:
        return False
    match = options[0]
    updated = merged_options(match[1], parameter)
    if updated is None:
        return False
    if updated != match[1]:
        backup = entry.with_suffix(".conf.lcru-backup")
        if not backup.exists():
            atomic_write(backup, original, stat.S_IMODE(entry.stat().st_mode))
        content = text[:match.start(1)] + updated + text[match.end(1):]
        atomic_write(entry, content.encode(), stat.S_IMODE(entry.stat().st_mode))
    return True


def efi_value(name):
    guid = "4a67b082-0a4c-41cf-b6c7-440b29bb8c4f"
    path = Path("/sys/firmware/efi/efivars") / f"{name}-{guid}"
    if path.is_file():
        return path.read_bytes()[4:].decode("utf-16-le").rstrip("\0")
    return ""


def configure_grub(parameter):
    # Debian-family GRUB on BIOS or UEFI. Require a matching active kernel
    # command line and the Debian tools/configuration, not just an installed GRUB.
    cfg = Path("/boot/grub/grub.cfg")
    directory = Path("/etc/default/grub.d")
    if not (cfg.is_file() and not cfg.is_symlink() and directory.is_dir()
            and shutil.which("update-grub") and shutil.which("grub-mkconfig")
            and Path("/etc/debian_version").exists()):
        return False
    cmdline = Path("/proc/cmdline").read_text().strip()
    image = re.search(r"(?:^| )BOOT_IMAGE=(\S+)", cmdline)
    if not image or merged_options(cmdline, parameter) is None:
        return False
    kernel = image[1].split(")")[-1]
    old = cfg.read_bytes()
    lines = re.findall(rb"^\s*linux(?:efi)?\s+(\S+)\s+([^\n]*)", old, re.M)
    if not any(path.decode() == kernel for path, _ in lines):
        return False
    if any(merged_options(args.decode(), parameter) is None for _, args in lines):
        return False
    drop = directory / "99-lcru-edid.cfg"
    desired = ('# Managed by LCRU\nGRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT} '
               + parameter + '"\n').encode()
    if drop.is_symlink() or (drop.exists() and drop.read_bytes() != desired):
        return False
    def applied(config):
        return any(path.decode() == kernel and all(t.encode() in args.split() for t in parameter.split())
                   for path, args in re.findall(rb"^\s*linux(?:efi)?\s+(\S+)\s+([^\n]*)", config, re.M))
    if applied(old):
        return True
    created = not drop.exists()
    with tempfile.TemporaryDirectory(dir=cfg.parent) as stage:
        candidate = Path(stage) / "grub.cfg"
        try:
            if created:
                atomic_write(drop, desired, 0o644)
            subprocess.run(["grub-mkconfig", "-o", str(candidate)], check=True)
            if not applied(candidate.read_bytes()):
                raise RuntimeError("Generated GRUB entry lacks the expected kernel options")
            backup = cfg.with_suffix(".cfg.lcru-backup")
            if not backup.exists():
                atomic_write(backup, old, stat.S_IMODE(cfg.stat().st_mode))
            os.replace(candidate, cfg)
        except BaseException:
            if created:
                drop.unlink(missing_ok=True)
            raise
    return True


def configure(parameter):
    loader = efi_value("LoaderInfo")
    if loader.startswith("systemd-boot ") and shutil.which("bootctl"):
        entry = efi_value("LoaderEntrySelected")
        if not re.fullmatch(r"[\w.-]+\.conf", entry):
            return False
        root = Path(subprocess.check_output(["bootctl", "-x"], text=True).strip())
        return root.is_absolute() and configure_entry(root / "loader/entries" / entry, parameter)
    if loader:
        return False
    if Path("/sys/firmware/efi").exists():
        if not shutil.which("efibootmgr"):
            return False
        entries = subprocess.check_output(["efibootmgr", "-v"], text=True)
        current = re.search(r"^BootCurrent: ([0-9A-Fa-f]{4})$", entries, re.M)
        if not current or not re.search(
            r"^Boot" + current[1] + r"\*?\s+.*\\EFI\\(?:ubuntu|debian)\\(?:shim|grub)[\w-]*\.efi\)",
            entries, re.M | re.I,
        ):
            return False
    return configure_grub(parameter)


if __name__ == "__main__":
    try:
        configured = configure(sys.argv[1])
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Boot configuration could not finish: {error}", file=sys.stderr)
        sys.exit(1)
    sys.exit(0 if configured else 3)
