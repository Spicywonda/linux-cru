import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import boot_config
import system_utils
from edid_parser import EDID

PARAMETER = system_utils.get_boot_parameter("DP-1")


class TestBootConfig(unittest.TestCase):
    def test_systemd_entry_preserves_original_and_is_repeatable(self):
        with tempfile.TemporaryDirectory() as directory:
            entry = Path(directory) / "linux.conf"
            original = b"title Linux\r\nlinux /vmlinuz\r\noptions root=UUID=abc quiet\r\n"
            entry.write_bytes(original)
            for _ in range(2):
                self.assertTrue(boot_config.configure_entry(entry, PARAMETER))
            self.assertEqual(entry.read_bytes(), original.replace(b"quiet", b"quiet " + PARAMETER.encode()))
            self.assertEqual(entry.with_suffix(".conf.lcru-backup").read_bytes(), original)

    def test_ambiguous_entries_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            entry = Path(directory) / "linux.conf"
            for options in ("options video=DP-1:d", "options $kernelopts", "options a\noptions b"):
                original = "linux /vmlinuz\n" + options + "\n"
                entry.write_text(original)
                self.assertFalse(boot_config.configure_entry(entry, PARAMETER))
                self.assertEqual(entry.read_text(), original)

    def test_grub_generation_and_failure_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def mapped(path):
                return root / str(path).lstrip("/") if str(path).startswith(("/boot/", "/etc/", "/proc/")) else Path(path)
            cfg = mapped("/boot/grub/grub.cfg")
            cfg.parent.mkdir(parents=True)
            cfg.write_text("linux /vmlinuz quiet\n")
            drop_dir = mapped("/etc/default/grub.d")
            drop_dir.mkdir(parents=True)
            mapped("/etc/debian_version").touch()
            cmdline = mapped("/proc/cmdline")
            cmdline.parent.mkdir()
            cmdline.write_text("BOOT_IMAGE=/vmlinuz quiet")
            def generate(command, check):
                self.assertTrue(check)
                self.assertTrue((drop_dir / "99-lcru-edid.cfg").exists())
                Path(command[-1]).write_text("linux /vmlinuz quiet " + PARAMETER + "\n")
            with patch.object(boot_config, "Path", side_effect=mapped), patch("shutil.which", return_value="tool"):
                with patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "grub-mkconfig")):
                    with self.assertRaises(subprocess.CalledProcessError):
                        boot_config.configure_grub(PARAMETER)
                self.assertEqual(list(drop_dir.iterdir()), [])
                self.assertEqual(cfg.read_text(), "linux /vmlinuz quiet\n")
                with patch("subprocess.run", side_effect=generate) as run:
                    for _ in range(2):
                        self.assertTrue(boot_config.configure_grub(PARAMETER))
                    self.assertEqual(run.call_count, 1)
                self.assertEqual(cfg.with_suffix(".cfg.lcru-backup").read_text(), "linux /vmlinuz quiet\n")

    def test_portable_script_and_embedded_python_parse(self):
        script = system_utils.generate_apply_script("DP-1", EDID().compile(), "card0")
        subprocess.run(["sh", "-n"], input=script, text=True, check=True)
        for marker in ("LCRU_PY", "LCRU_BOOT"):
            source = script.split("'" + marker + "'", 1)[1].split("\n", 1)[1].split("\n" + marker, 1)[0]
            compile(source, marker, "exec")

    def test_linux_without_drm_has_no_preview_connectors(self):
        with patch("platform.system", return_value="Linux"), patch.object(os.path, "isdir", return_value=False):
            self.assertEqual(system_utils.detect_monitors(), [])
