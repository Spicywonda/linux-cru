import struct

class DetailedTiming:
    def __init__(self, pixel_clock_hz=0, h_active=0, h_blanking=0, v_active=0, v_blanking=0,
                 h_sync_offset=0, h_sync_pulse_width=0, v_sync_offset=0, v_sync_pulse_width=0,
                 h_image_size_mm=0, v_image_size_mm=0, h_border=0, v_border=0,
                 interlaced=False, sync_type=3, h_sync_polarity=True, v_sync_polarity=True):
        self.pixel_clock_hz = pixel_clock_hz
        self.h_active = h_active
        self.h_blanking = h_blanking
        self.v_active = v_active
        self.v_blanking = v_blanking
        self.h_sync_offset = h_sync_offset
        self.h_sync_pulse_width = h_sync_pulse_width
        self.v_sync_offset = v_sync_offset
        self.v_sync_pulse_width = v_sync_pulse_width
        self.h_image_size_mm = h_image_size_mm
        self.v_image_size_mm = v_image_size_mm
        self.h_border = h_border
        self.v_border = v_border
        self.interlaced = interlaced
        self.sync_type = sync_type # 3 = digital separate
        self.h_sync_polarity = h_sync_polarity
        self.v_sync_polarity = v_sync_polarity

    @classmethod
    def from_bytes(cls, b):
        if len(b) < 18:
            return None
        
        pixel_clock_hz = (b[0] | (b[1] << 8)) * 10000
        if pixel_clock_hz == 0:
            return None # Not a DTD (it's a Display Descriptor)
            
        h_active = b[2] | ((b[4] & 0xF0) << 4)
        h_blanking = b[3] | ((b[4] & 0x0F) << 8)
        v_active = b[5] | ((b[7] & 0xF0) << 4)
        v_blanking = b[6] | ((b[7] & 0x0F) << 8)
        
        h_sync_offset = b[8] | ((b[11] & 0xC0) << 2)
        h_sync_pulse_width = b[9] | ((b[11] & 0x30) << 4)
        
        v_sync_offset = (b[10] >> 4) | ((b[11] & 0x0C) << 2)
        v_sync_pulse_width = (b[10] & 0x0F) | ((b[11] & 0x03) << 4)
        
        h_image_size_mm = b[12] | ((b[14] & 0xF0) << 4)
        v_image_size_mm = b[13] | ((b[14] & 0x0F) << 8)
        
        h_border = b[15]
        v_border = b[16]
        
        flags = b[17]
        interlaced = bool(flags & 0x80)
        sync_type = (flags >> 3) & 0x03
        
        h_sync_polarity = True
        v_sync_polarity = True
        if sync_type == 3: # digital separate
            h_sync_polarity = bool(flags & 0x02)
            v_sync_polarity = bool(flags & 0x04)
            
        return cls(
            pixel_clock_hz=pixel_clock_hz,
            h_active=h_active,
            h_blanking=h_blanking,
            v_active=v_active,
            v_blanking=v_blanking,
            h_sync_offset=h_sync_offset,
            h_sync_pulse_width=h_sync_pulse_width,
            v_sync_offset=v_sync_offset,
            v_sync_pulse_width=v_sync_pulse_width,
            h_image_size_mm=h_image_size_mm,
            v_image_size_mm=v_image_size_mm,
            h_border=h_border,
            v_border=v_border,
            interlaced=interlaced,
            sync_type=sync_type,
            h_sync_polarity=h_sync_polarity,
            v_sync_polarity=v_sync_polarity
        )

    def to_bytes(self):
        b = bytearray(18)
        clk = self.pixel_clock_hz // 10000
        b[0] = clk & 0xFF
        b[1] = (clk >> 8) & 0xFF
        
        b[2] = self.h_active & 0xFF
        b[3] = self.h_blanking & 0xFF
        b[4] = ((self.h_active >> 4) & 0xF0) | ((self.h_blanking >> 8) & 0x0F)
        
        b[5] = self.v_active & 0xFF
        b[6] = self.v_blanking & 0xFF
        b[7] = ((self.v_active >> 4) & 0xF0) | ((self.v_blanking >> 8) & 0x0F)
        
        b[8] = self.h_sync_offset & 0xFF
        b[9] = self.h_sync_pulse_width & 0xFF
        b[10] = ((self.v_sync_offset & 0x0F) << 4) | (self.v_sync_pulse_width & 0x0F)
        
        b[11] = (
            ((self.h_sync_offset >> 2) & 0xC0) |
            ((self.h_sync_pulse_width >> 4) & 0x30) |
            ((self.v_sync_offset >> 2) & 0x0C) |
            ((self.v_sync_pulse_width >> 4) & 0x03)
        )
        
        b[12] = self.h_image_size_mm & 0xFF
        b[13] = self.v_image_size_mm & 0xFF
        b[14] = ((self.h_image_size_mm >> 4) & 0xF0) | ((self.v_image_size_mm >> 8) & 0x0F)
        
        b[15] = self.h_border
        b[16] = self.v_border
        
        flags = 0
        if self.interlaced:
            flags |= 0x80
        flags |= (self.sync_type & 0x03) << 3
        if self.sync_type == 3:
            if self.h_sync_polarity:
                flags |= 0x02
            if self.v_sync_polarity:
                flags |= 0x04
        b[17] = flags
        
        return bytes(b)

    def get_refresh_rate(self):
        h_total = self.h_active + self.h_blanking
        v_total = self.v_active + self.v_blanking
        if h_total == 0 or v_total == 0:
            return 0.0
        rate = self.pixel_clock_hz / (h_total * v_total)
        if self.interlaced:
            rate *= 2.0
        return round(rate, 3)

    def __str__(self):
        refresh = self.get_refresh_rate()
        mode_str = f"{self.h_active}x{self.v_active} @ {refresh}Hz"
        if self.interlaced:
            mode_str += " (Interlaced)"
        return f"{mode_str} ({self.pixel_clock_hz/1000000.0:.2f} MHz)"


class DisplayDescriptor:
    def __init__(self, tag_type=0xFC, content=b""):
        self.tag_type = tag_type # 0xFC = Monitor Name, 0xFF = Serial, 0xFD = Limits, 0xFE = Text
        self.content = content # bytes

    @classmethod
    def from_bytes(cls, b):
        if len(b) < 18:
            return None
        # Verify it's a Display Descriptor (first two bytes are 0, third is 0)
        if b[0] != 0 or b[1] != 0 or b[2] != 0:
            return None
        tag_type = b[3]
        content = b[5:18]
        return cls(tag_type=tag_type, content=content)

    def to_bytes(self):
        b = bytearray(18)
        b[0] = 0x00
        b[1] = 0x00
        b[2] = 0x00
        b[3] = self.tag_type
        b[4] = 0x00
        # Copy content, pad with spaces / newline if text
        payload = self.content[:13]
        b[5:5+len(payload)] = payload
        if len(payload) < 13:
            # If it's a text type descriptor, standard requires ending with 0x0A and padding with 0x20
            if self.tag_type in (0xFC, 0xFE, 0xFF):
                if len(payload) == 0 or payload[-1] != 0x0A:
                    b[5+len(payload)] = 0x0A
                    for idx in range(5+len(payload)+1, 18):
                        b[idx] = 0x20
                else:
                    for idx in range(5+len(payload), 18):
                        b[idx] = 0x20
            else:
                for idx in range(5+len(payload), 18):
                    b[idx] = 0x00
        return bytes(b)

    def get_text(self):
        if self.tag_type in (0xFC, 0xFE, 0xFF):
            try:
                # Remove trailing newline / spaces
                text = self.content.decode('ascii', errors='ignore')
                if '\n' in text:
                    text = text.split('\n')[0]
                return text.strip()
            except Exception:
                return ""
        return ""

    def set_text(self, text):
        if self.tag_type in (0xFC, 0xFE, 0xFF):
            raw = text.encode('ascii', errors='ignore')[:13]
            self.content = raw


class CTAExtension:
    """
    Parses and represents a CTA-861 (CEA-861) Extension Block.
    """
    def __init__(self, revision=3, dtds=None, data_blocks=None, underscan=False, audio=False, ycbcr444=False, ycbcr422=False):
        self.revision = revision
        self.dtds = dtds if dtds is not None else []
        self.data_blocks = data_blocks if data_blocks is not None else []
        self.underscan = underscan
        self.audio = audio
        self.ycbcr444 = ycbcr444
        self.ycbcr422 = ycbcr422

    @classmethod
    def from_bytes(cls, b):
        if len(b) < 128 or b[0] != 0x02:
            return None # Not a CTA block
            
        revision = b[1]
        dtd_offset = b[2]
        flags = b[3]
        
        underscan = bool(flags & 0x80)
        audio = bool(flags & 0x40)
        ycbcr444 = bool(flags & 0x20)
        ycbcr422 = bool(flags & 0x10)
        
        # Parse data block collection
        data_blocks = []
        offset = 4
        # data blocks are between index 4 and dtd_offset (if dtd_offset is 0, they can occupy up to 127)
        limit = dtd_offset if dtd_offset > 0 else 127
        while offset < limit - 1:
            header = b[offset]
            if header == 0 or header == 0xFF: # padding
                break
            tag = (header >> 5) & 0x07
            length = header & 0x1F
            if offset + 1 + length > limit:
                break
            payload = b[offset+1 : offset+1+length]
            data_blocks.append({'tag': tag, 'payload': payload})
            offset += 1 + length
            
        # Parse DTDs
        dtds = []
        if dtd_offset > 0 and dtd_offset < 127:
            offset = dtd_offset
            while offset < 126 - 18:
                block = b[offset : offset+18]
                if block[0] == 0 and block[1] == 0:
                    # padding or display descriptor (should not be in CTA usually)
                    break
                dtd = DetailedTiming.from_bytes(block)
                if dtd:
                    dtds.append(dtd)
                else:
                    break
                offset += 18
                
        return cls(revision=revision, dtds=dtds, data_blocks=data_blocks,
                   underscan=underscan, audio=audio, ycbcr444=ycbcr444, ycbcr422=ycbcr422)

    def to_bytes(self):
        b = bytearray(128)
        b[0] = 0x02 # CTA Tag
        b[1] = self.revision
        
        # We will calculate DTD offset after packing data blocks
        # First pack data blocks starting at index 4
        offset = 4
        for db in self.data_blocks:
            tag = db['tag']
            payload = db['payload']
            length = len(payload) & 0x1F
            header = (tag << 5) | length
            b[offset] = header
            b[offset+1 : offset+1+length] = payload
            offset += 1 + length
            
        # Write DTD offset
        dtd_offset = offset
        # Align DTD offset? No, just put DTDs here
        # If there are no DTDs, dtd_offset can be 0 or point to the end
        if len(self.dtds) > 0:
            b[2] = dtd_offset
        else:
            b[2] = 0 # No DTDs
            
        # Flags
        flags = 0
        if self.underscan: flags |= 0x80
        if self.audio: flags |= 0x40
        if self.ycbcr444: flags |= 0x20
        if self.ycbcr422: flags |= 0x10
        b[3] = flags
        
        # Write DTDs
        if len(self.dtds) > 0:
            offset = dtd_offset
            for dtd in self.dtds:
                if offset + 18 > 126:
                    break # Overfill protection
                b[offset : offset+18] = dtd.to_bytes()
                offset += 18
                
        # Fill padding bytes up to 126 with 0
        for i in range(offset, 126):
            b[i] = 0x00
            
        # Calculate checksum at 127
        checksum = 0
        for i in range(127):
            checksum = (checksum + b[i]) & 0xFF
        b[127] = (256 - checksum) & 0xFF
        
        return bytes(b)


class EDID:
    def __init__(self, raw_bytes=None):
        self.manufacturer_id = "SAM"
        self.product_code = 0
        self.serial_number = 0
        self.week = 1
        self.year = 2026
        self.version = 1
        self.revision = 4
        self.video_input = 0xA5 # Digital, 8-bit depth, DisplayPort (typical)
        self.width_cm = 53
        self.height_cm = 30
        self.gamma = 120 # Gamma 2.2
        self.features = 0xEA
        
        self.established_timings = bytearray(3)
        self.standard_timings = [] # list of dicts: {'width', 'aspect_ratio', 'refresh_rate'}
        self.descriptors = [] # list of DetailedTiming or DisplayDescriptor (exactly 4)
        self.extensions = [] # list of CTAExtension or raw bytes
        
        if raw_bytes:
            self.parse(raw_bytes)
        else:
            # Initialize with empty/default items
            self.descriptors = [
                DisplayDescriptor(0xFC, b"LCRU Monitor"), # Name
                DisplayDescriptor(0xFE, b"LCRU Default"), # Text
                DisplayDescriptor(0xFD, b"\x30\x55\x1e\x50\x11\x00\x0a\x20\x20\x20\x20\x20\x20"), # Range Limits (typical)
                DisplayDescriptor(0xFF, b"000000000000") # Serial
            ]
            self.standard_timings = [{'width': 1920, 'aspect_ratio': '16:9', 'refresh_rate': 60}]

    def parse(self, raw):
        if len(raw) < 128:
            raise ValueError("EDID length must be at least 128 bytes")
            
        # Verify header
        if raw[:8] != b'\x00\xff\xff\xff\xff\xff\xff\x00':
            raise ValueError("Invalid EDID header")
            
        # Manufacturer ID
        b1, b2 = raw[8], raw[9]
        c1 = chr(((b1 & 0x7C) >> 2) + 64)
        c2 = chr((((b1 & 0x03) << 3) | ((b2 & 0xE0) >> 5)) + 64)
        c3 = chr((b2 & 0x1F) + 64)
        self.manufacturer_id = c1 + c2 + c3
        
        self.product_code = raw[10] | (raw[11] << 8)
        self.serial_number = raw[12] | (raw[13] << 8) | (raw[14] << 16) | (raw[15] << 24)
        self.week = raw[16]
        self.year = raw[17] + 1990
        
        self.version = raw[18]
        self.revision = raw[19]
        self.video_input = raw[20]
        self.width_cm = raw[21]
        self.height_cm = raw[22]
        self.gamma = raw[23]
        self.features = raw[24]
        
        self.established_timings = bytearray(raw[35:38])
        
        # Standard timings (8 timings of 2 bytes each)
        self.standard_timings = []
        for i in range(8):
            offset = 38 + i * 2
            b1 = raw[offset]
            b2 = raw[offset+1]
            if b1 == 0x01 and b2 == 0x01:
                continue # Unused
            
            width = (b1 + 31) * 8
            ar_code = (b2 >> 6) & 0x03
            ar_map = {0: '16:10', 1: '4:3', 2: '5:4', 3: '16:9'}
            ar = ar_map.get(ar_code, '16:9')
            refresh = (b2 & 0x3F) + 60
            
            self.standard_timings.append({
                'width': width,
                'aspect_ratio': ar,
                'refresh_rate': refresh
            })
            
        # Descriptors (4 blocks of 18 bytes)
        self.descriptors = []
        for i in range(4):
            offset = 54 + i * 18
            block = raw[offset : offset+18]
            # check if it is DetailedTiming
            dtd = DetailedTiming.from_bytes(block)
            if dtd:
                self.descriptors.append(dtd)
            else:
                desc = DisplayDescriptor.from_bytes(block)
                if desc:
                    self.descriptors.append(desc)
                else:
                    # Fallback to display descriptor
                    self.descriptors.append(DisplayDescriptor(0xFE, block[5:18]))
                    
        # Parse extensions
        ext_count = raw[126]
        self.extensions = []
        for i in range(ext_count):
            if len(raw) < 128 + (i + 1) * 128:
                break
            ext_offset = 128 + i * 128
            ext_block = raw[ext_offset : ext_offset+128]
            if ext_block[0] == 0x02:
                # CTA Extension
                cta = CTAExtension.from_bytes(ext_block)
                if cta:
                    self.extensions.append(cta)
                else:
                    self.extensions.append(ext_block)
            else:
                # Store raw block
                self.extensions.append(ext_block)

    def compile(self):
        b = bytearray(128)
        # Header
        b[0:8] = b'\x00\xff\xff\xff\xff\xff\xff\x00'
        
        # Manufacturer ID
        m_id = self.manufacturer_id.upper()
        if len(m_id) != 3:
            m_id = "SAM"
        c1 = ord(m_id[0]) - 64
        c2 = ord(m_id[1]) - 64
        c3 = ord(m_id[2]) - 64
        b1 = ((c1 & 0x1F) << 2) | ((c2 & 0x18) >> 3)
        b2 = ((c2 & 0x07) << 5) | (c3 & 0x1F)
        b[8] = b1
        b[9] = b2
        
        # Product Code
        b[10] = self.product_code & 0xFF
        b[11] = (self.product_code >> 8) & 0xFF
        
        # Serial Number
        b[12] = self.serial_number & 0xFF
        b[13] = (self.serial_number >> 8) & 0xFF
        b[14] = (self.serial_number >> 16) & 0xFF
        b[15] = (self.serial_number >> 24) & 0xFF
        
        # Week / Year
        b[16] = self.week
        b[17] = max(0, min(255, self.year - 1990))
        
        # Version / Revision
        b[18] = self.version
        b[19] = self.revision
        
        # Video Input, physical size, gamma, features
        b[20] = self.video_input
        b[21] = self.width_cm
        b[22] = self.height_cm
        b[23] = self.gamma
        b[24] = self.features
        
        # Standard established timings (copy)
        b[35:38] = self.established_timings
        
        # Standard timings
        for i in range(8):
            offset = 38 + i * 2
            if i < len(self.standard_timings):
                st = self.standard_timings[i]
                w = st['width']
                b1_val = (w // 8) - 31
                
                ar_map = {'16:10': 0, '4:3': 1, '5:4': 2, '16:9': 3}
                ar_code = ar_map.get(st['aspect_ratio'], 3)
                refresh_code = (st['refresh_rate'] - 60) & 0x3F
                b2_val = (ar_code << 6) | refresh_code
                
                b[offset] = max(1, min(254, b1_val))
                b[offset+1] = b2_val
            else:
                b[offset] = 0x01
                b[offset+1] = 0x01
                
        # Descriptors
        for i in range(4):
            offset = 54 + i * 18
            desc = self.descriptors[i]
            if isinstance(desc, DetailedTiming):
                b[offset : offset+18] = desc.to_bytes()
            elif isinstance(desc, DisplayDescriptor):
                b[offset : offset+18] = desc.to_bytes()
            else:
                b[offset : offset+18] = b'\x00' * 18
                
        # Write extension count
        b[126] = len(self.extensions)
        
        # Calculate checksum for block 0
        checksum = 0
        for i in range(127):
            checksum = (checksum + b[i]) & 0xFF
        b[127] = (256 - checksum) & 0xFF
        
        # Append extension blocks
        out = bytearray(b)
        for ext in self.extensions:
            if isinstance(ext, CTAExtension):
                out.extend(ext.to_bytes())
            elif isinstance(ext, bytes) or isinstance(ext, bytearray):
                out.extend(ext[:128])
            else:
                out.extend(b'\x00' * 128)
                
        return bytes(out)

    def get_monitor_name(self):
        for desc in self.descriptors:
            if isinstance(desc, DisplayDescriptor) and desc.tag_type == 0xFC:
                return desc.get_text()
        return "Unknown"

    def set_monitor_name(self, name):
        # Find existing name descriptor, or replace the last DisplayDescriptor that isn't name
        for desc in self.descriptors:
            if isinstance(desc, DisplayDescriptor) and desc.tag_type == 0xFC:
                desc.set_text(name)
                return
        # If not found, replace the first non-DTD display descriptor
        for idx, desc in enumerate(self.descriptors):
            if isinstance(desc, DisplayDescriptor):
                self.descriptors[idx] = DisplayDescriptor(0xFC, name.encode('ascii')[:13])
                return

    def get_detailed_resolutions(self):
        dtds = []
        # Get from base block
        for desc in self.descriptors:
            if isinstance(desc, DetailedTiming):
                dtds.append(desc)
        # Get from CTA extensions
        for ext in self.extensions:
            if isinstance(ext, CTAExtension):
                dtds.extend(ext.dtds)
        return dtds

    def remove_extension_blocks(self):
        """
        Removes all extension blocks, resetting extension count to 0.
        This forces HDMI TVs to act as normal PC monitors.
        """
        self.extensions = []
