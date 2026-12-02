import os
import unittest
from unittest.mock import patch

import system_utils

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from edid_parser import EDID, CTAExtension, DetailedTiming
    from ui.apply_wizard import ApplyWizard
    from ui.extension_dialog import ExtensionDialog
    from ui.main_window import MainWindow
    from ui.timing_dialog import TimingDialog
except ImportError:
    QApplication = None
    ApplyWizard = None
    ExtensionDialog = None
    MainWindow = None
    TimingDialog = None


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class TestUISmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_main_window_can_be_constructed(self):
        window = MainWindow()
        self.assertEqual(window.windowTitle(), "LCRU - Linux Custom Resolution Utility")
        self.assertIsNotNone(window.centralWidget())
        window.close()

    def test_invalid_display_disables_editor_and_actions(self):
        monitor = dict(system_utils.get_mock_monitors()[0], edid_bytes=b"invalid")
        with patch.object(system_utils, "detect_monitors", return_value=[monitor]):
            window = MainWindow()
            self.assertFalse(window.apply_sys_btn.isEnabled())
            self.assertFalse(window.export_btn.isEnabled())
            self.assertFalse(window.det_add_btn.isEnabled())
            window.close()

    def test_refresh_selects_valid_display_and_preserves_edits(self):
        monitors = system_utils.get_mock_monitors()
        monitors[0]["edid_bytes"] = b"invalid"
        with patch.object(system_utils, "detect_monitors", return_value=monitors):
            window = MainWindow()
            self.assertEqual(window.monitor_combo.currentIndex(), 1)
            edited = window.edid
            monitors.reverse()
            window.refresh_monitors()
            self.assertEqual(window.monitor_combo.currentIndex(), 0)
            self.assertIs(window.edid, edited)
            window.close()

    def test_new_timing_uses_nominal_60_hz_reference(self):
        dialog = TimingDialog()
        self.assertEqual(dialog.refresh_spin.value(), 60.0)
        self.assertEqual(dialog.get_result().pixel_clock_hz, 138_500_000)
        dialog.close()

    def test_existing_timing_opens_in_manual_mode_without_recalculation(self):
        timing = DetailedTiming(
            pixel_clock_hz=148_500_000,
            h_active=1920,
            h_blanking=280,
            v_active=1080,
            v_blanking=45,
            h_sync_offset=88,
            h_sync_pulse_width=44,
            v_sync_offset=4,
            v_sync_pulse_width=5,
        )
        dialog = TimingDialog(dtd=timing)
        self.assertEqual(dialog.standard_combo.currentIndex(), 0)
        self.assertEqual(dialog.get_result().pixel_clock_hz, 148_500_000)
        self.assertEqual(dialog.get_result().h_blanking, 280)
        dialog.close()

    def test_cta_dialog_with_timing_can_be_constructed(self):
        timing = DetailedTiming(
            pixel_clock_hz=25_170_000,
            h_active=640,
            h_blanking=160,
            v_active=480,
            v_blanking=45,
            h_sync_offset=16,
            h_sync_pulse_width=96,
            v_sync_offset=10,
            v_sync_pulse_width=2,
        )
        original = CTAExtension(dtds=[timing])
        dialog = ExtensionDialog(cta=original)
        self.assertEqual(dialog.res_list.count(), 1)
        self.assertIn("1 of", dialog.capacity_label.text())
        dialog.close()

    def test_apply_wizard_can_preview_portable_script(self):
        dialog = ApplyWizard(connector="DP-1", edid_bytes=EDID().compile(), card="card0")
        self.assertIn("update-initramfs", dialog.script_content)
        self.assertIn("lcru_DP-1_card0.bin", dialog.boot_parameter)
        dialog.close()


if __name__ == "__main__":
    unittest.main()
