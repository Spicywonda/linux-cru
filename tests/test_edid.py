import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from edid_parser import (  # noqa: E402
    EDID,
    CTAExtension,
    DetailedTiming,
    RawDescriptor,
)
from system_utils import generate_apply_script, get_boot_parameter  # noqa: E402
from timing_calculator import calculate_cvt  # noqa: E402


class TestEDID(unittest.TestCase):
    def test_default_edid_compilation(self):
        data = EDID().compile()
        self.assertEqual(len(data), 128)
        self.assertEqual(data[:8], b"\x00\xff\xff\xff\xff\xff\xff\x00")
        self.assertEqual(sum(data) & 0xFF, 0)

    def test_edid_roundtrip_preserves_identity_and_chromaticity(self):
        edid = EDID()
        edid.set_monitor_name("Test Monitor")
        edid.product_code = 1234
        edid.serial_number = 567890
        edid.chromaticity = bytes(range(10, 20))
        parsed = EDID(edid.compile())
        self.assertEqual(parsed.get_monitor_name(), "Test Monitor")
        self.assertEqual(parsed.product_code, 1234)
        self.assertEqual(parsed.serial_number, 567890)
        self.assertEqual(parsed.chromaticity, bytes(range(10, 20)))

    def test_unknown_base_descriptor_is_preserved(self):
        data = bytearray(EDID().compile())
        unknown = b"\x00\x00\x01" + bytes(range(3, 18))
        data[54:72] = unknown
        data[127] = (-sum(data[:127])) & 0xFF
        parsed = EDID(bytes(data))
        self.assertIsInstance(parsed.descriptors[0], RawDescriptor)
        self.assertEqual(parsed.compile()[54:72], unknown)

    def test_invalid_checksum_is_rejected(self):
        data = bytearray(EDID().compile())
        data[20] ^= 1
        with self.assertRaisesRegex(ValueError, "checksum"):
            EDID(bytes(data))

    def test_detailed_timing_overflow_is_rejected(self):
        timing = DetailedTiming(
            pixel_clock_hz=1_000_000_000,
            h_active=7680,
            h_blanking=320,
            v_active=4320,
            v_blanking=90,
            h_sync_offset=88,
            h_sync_pulse_width=44,
            v_sync_offset=4,
            v_sync_pulse_width=5,
        )
        with self.assertRaises(ValueError):
            timing.to_bytes()

    def test_standard_timing_overflow_is_rejected(self):
        edid = EDID()
        edid.standard_timings = [{"width": 7680, "aspect_ratio": "16:9", "refresh_rate": 60}]
        with self.assertRaisesRegex(ValueError, "standard timing width"):
            edid.compile()

    def test_strip_extension_blocks(self):
        edid = EDID()
        edid.extensions.append(CTAExtension(revision=3, audio=True, ycbcr444=True))
        with_extension = edid.compile()
        self.assertEqual(len(with_extension), 256)
        self.assertEqual(sum(with_extension[128:]) & 0xFF, 0)
        edid.remove_extension_blocks()
        stripped = edid.compile()
        self.assertEqual(len(stripped), 128)
        self.assertEqual(stripped[126], 0)
        self.assertEqual(sum(stripped) & 0xFF, 0)


class TestCTA(unittest.TestCase):
    @staticmethod
    def timing():
        return DetailedTiming(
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

    def test_native_count_and_data_blocks_roundtrip(self):
        extension = CTAExtension(
            revision=3,
            dtds=[self.timing()],
            data_blocks=[{"tag": 1, "payload": b"\x09\x07\x07"}],
            audio=True,
            native_dtd_count=1,
        )
        data = extension.to_bytes()
        parsed = CTAExtension.from_bytes(data)
        self.assertIsNotNone(parsed)
        self.assertEqual(data[3] & 0x0F, 1)
        self.assertEqual(parsed.native_dtd_count, 1)
        self.assertEqual(parsed.data_blocks, extension.data_blocks)
        self.assertEqual(len(parsed.dtds), 1)

    def test_data_blocks_without_dtd_have_nonzero_offset(self):
        extension = CTAExtension(data_blocks=[{"tag": 1, "payload": b"\x09\x07\x07"}])
        data = extension.to_bytes()
        self.assertEqual(data[2], 8)
        parsed = CTAExtension.from_bytes(data)
        self.assertEqual(parsed.data_blocks, extension.data_blocks)

    def test_tail_dtd_is_parsed(self):
        data = bytearray(128)
        data[0], data[1], data[2] = 0x02, 3, 108
        data[108:126] = self.timing().to_bytes()
        data[127] = (-sum(data[:127])) & 0xFF
        parsed = CTAExtension.from_bytes(bytes(data))
        self.assertEqual(len(parsed.dtds), 1)

    def test_overfilled_cta_is_rejected(self):
        extension = CTAExtension(dtds=[self.timing()] * 10)
        with self.assertRaisesRegex(ValueError, "CTA block is full"):
            extension.to_bytes()


class TestTimings(unittest.TestCase):
    def test_cvt_rb_v1_matches_reference_modeline(self):
        result = calculate_cvt(1920, 1080, 60.0, reduced="v1")
        self.assertEqual(result["pixel_clock"], 138_500_000)
        self.assertEqual(result["h_front_porch"], 48)
        self.assertEqual(result["h_sync_width"], 32)
        self.assertEqual(result["h_back_porch"], 80)
        self.assertEqual(
            result["v_front_porch"] + result["v_sync_width"] + result["v_back_porch"],
            31,
        )

    def test_standard_cvt_matches_reference_modeline(self):
        result = calculate_cvt(1920, 1080, 60.0, reduced="none")
        self.assertEqual(result["pixel_clock"], 173_000_000)
        self.assertEqual(
            result["h_active"]
            + result["h_front_porch"]
            + result["h_sync_width"]
            + result["h_back_porch"],
            2576,
        )
        self.assertEqual(
            result["v_active"]
            + result["v_front_porch"]
            + result["v_sync_width"]
            + result["v_back_porch"],
            1120,
        )

    def test_interlaced_timing_uses_one_field_without_double_counting(self):
        result = calculate_cvt(1920, 1080, 60.0, reduced="v1", interlaced=True)
        self.assertEqual(result["v_active"], 540)
        self.assertEqual(result["pixel_clock"], 69_250_000)
        timing = DetailedTiming(
            pixel_clock_hz=result["pixel_clock"],
            h_active=result["h_active"],
            h_blanking=result["h_front_porch"] + result["h_sync_width"] + result["h_back_porch"],
            v_active=result["v_active"],
            v_blanking=result["v_front_porch"] + result["v_sync_width"] + result["v_back_porch"],
            h_sync_offset=result["h_front_porch"],
            h_sync_pulse_width=result["h_sync_width"],
            v_sync_offset=result["v_front_porch"],
            v_sync_pulse_width=result["v_sync_width"],
            interlaced=True,
        )
        self.assertGreater(timing.get_refresh_rate(), 59)
        self.assertLess(timing.get_refresh_rate(), 61)
        self.assertIn("1920x1080i", str(timing))


class TestInstaller(unittest.TestCase):
    def test_boot_parameter_rejects_shell_metacharacters(self):
        with self.assertRaises(ValueError):
            get_boot_parameter("HDMI-A-1;reboot")

    def test_script_supports_major_initramfs_builders(self):
        script = generate_apply_script("HDMI-A-1", EDID().compile(), "card0")
        for marker in (
            "mkinitcpio -P",
            "update-initramfs -u -k all",
            "dracut --regenerate-all --force",
            "/usr/lib/booster/regenerate_images",
        ):
            self.assertIn(marker, script)
        self.assertIn("No supported initramfs builder found", script)
        self.assertIn("drm.edid_firmware=HDMI-A-1:edid/lcru_HDMI-A-1_card0.bin", script)


if __name__ == "__main__":
    unittest.main()
