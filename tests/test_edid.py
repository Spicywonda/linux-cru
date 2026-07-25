import unittest
import sys
import os

# Add parent directory to path so we can import our modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from edid_parser import EDID, DetailedTiming, DisplayDescriptor, CTAExtension
from timing_calculator import calculate_cvt

class TestEDID(unittest.TestCase):
    def test_default_edid_compilation(self):
        """Test that default EDID parses and compiles correctly."""
        edid = EDID()
        compiled_bytes = edid.compile()
        self.assertEqual(len(compiled_bytes), 128)
        
        # Check header
        self.assertEqual(compiled_bytes[:8], b'\x00\xff\xff\xff\xff\xff\xff\x00')
        
        # Check checksum
        checksum = sum(compiled_bytes) & 0xFF
        self.assertEqual(checksum, 0)

    def test_edid_roundtrip(self):
        """Test that compiling and parsing an EDID maintains consistency."""
        edid = EDID()
        edid.set_monitor_name("Test Monitor")
        edid.product_code = 1234
        edid.serial_number = 567890
        
        data = edid.compile()
        
        edid2 = EDID(data)
        self.assertEqual(edid2.get_monitor_name(), "Test Monitor")
        self.assertEqual(edid2.product_code, 1234)
        self.assertEqual(edid2.serial_number, 567890)

    def test_cvt_rb_calculation(self):
        """Test that CVT-RB (Reduced Blanking v1) calculations match standard modelines."""
        # 1920x1080 @ 60Hz CVT-RB
        res = calculate_cvt(1920, 1080, 60.0, reduced='v1')
        
        self.assertEqual(res['h_active'], 1920)
        self.assertEqual(res['v_active'], 1080)
        # H blank is fixed at 160, so H total is 1920 + 160 = 2080
        self.assertEqual(res['h_front_porch'] + res['h_sync_width'] + res['h_back_porch'], 160)
        
        # V blank is calculated. Let's verify pixel clock is aligned to 250kHz steps
        self.assertEqual(res['pixel_clock'] % 250000, 0)
        
        # Standard values for 1920x1080 @ 60Hz CVT-RB: H Total=2080, V Total=1111, Clock=138.75 MHz
        self.assertEqual(res['pixel_clock'], 138750000)

    def test_strip_extension_blocks(self):
        """Test that removing extension blocks reduces size to 128 bytes and is valid."""
        edid = EDID()
        
        # Add a mock extension block
        cta = CTAExtension(revision=3, audio=True, ycbcr444=True)
        edid.extensions.append(cta)
        
        compiled_with_ext = edid.compile()
        self.assertEqual(len(compiled_with_ext), 256)
        self.assertEqual(compiled_with_ext[126], 1) # extension count
        
        # Verify checksum on both blocks
        self.assertEqual(sum(compiled_with_ext[:128]) & 0xFF, 0)
        self.assertEqual(sum(compiled_with_ext[128:]) & 0xFF, 0)
        
        # Strip extension
        edid.remove_extension_blocks()
        compiled_stripped = edid.compile()
        self.assertEqual(len(compiled_stripped), 128)
        self.assertEqual(compiled_stripped[126], 0)
        self.assertEqual(sum(compiled_stripped) & 0xFF, 0)

if __name__ == '__main__':
    unittest.main()
