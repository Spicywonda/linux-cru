"""Small, lossless EDID 1.x and CTA-861 codec used by LCRU.

The editor intentionally supports only structures it can serialize safely. Unknown
base descriptors and non-CTA extension blocks are retained byte-for-byte.
"""

from __future__ import annotations

from dataclasses import dataclass

EDID_BLOCK_SIZE = 128
EDID_HEADER = b"\x00\xff\xff\xff\xff\xff\xff\x00"


def _check_range(name: str, value: int, minimum: int, maximum: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum} (got {value})")
    return value


def _checksum_is_valid(block: bytes) -> bool:
    return len(block) == EDID_BLOCK_SIZE and sum(block) & 0xFF == 0


@dataclass
class DetailedTiming:
    pixel_clock_hz: int = 0
    h_active: int = 0
    h_blanking: int = 0
    v_active: int = 0
    v_blanking: int = 0
    h_sync_offset: int = 0
    h_sync_pulse_width: int = 0
    v_sync_offset: int = 0
    v_sync_pulse_width: int = 0
    h_image_size_mm: int = 0
    v_image_size_mm: int = 0
    h_border: int = 0
    v_border: int = 0
    interlaced: bool = False
    sync_type: int = 3
    h_sync_polarity: bool = True
    v_sync_polarity: bool = True

    @classmethod
    def from_bytes(cls, raw: bytes) -> DetailedTiming | None:
        if len(raw) < 18:
            return None
        pixel_clock_hz = (raw[0] | raw[1] << 8) * 10_000
        if pixel_clock_hz == 0:
            return None

        flags = raw[17]
        sync_type = flags >> 3 & 0x03
        h_positive = True
        v_positive = True
        if sync_type == 3:
            h_positive = bool(flags & 0x02)
            v_positive = bool(flags & 0x04)

        return cls(
            pixel_clock_hz=pixel_clock_hz,
            h_active=raw[2] | (raw[4] & 0xF0) << 4,
            h_blanking=raw[3] | (raw[4] & 0x0F) << 8,
            v_active=raw[5] | (raw[7] & 0xF0) << 4,
            v_blanking=raw[6] | (raw[7] & 0x0F) << 8,
            h_sync_offset=raw[8] | (raw[11] & 0xC0) << 2,
            h_sync_pulse_width=raw[9] | (raw[11] & 0x30) << 4,
            v_sync_offset=raw[10] >> 4 | (raw[11] & 0x0C) << 2,
            v_sync_pulse_width=raw[10] & 0x0F | (raw[11] & 0x03) << 4,
            h_image_size_mm=raw[12] | (raw[14] & 0xF0) << 4,
            v_image_size_mm=raw[13] | (raw[14] & 0x0F) << 8,
            h_border=raw[15],
            v_border=raw[16],
            interlaced=bool(flags & 0x80),
            sync_type=sync_type,
            h_sync_polarity=h_positive,
            v_sync_polarity=v_positive,
        )

    def _validate(self) -> None:
        _check_range("pixel clock", self.pixel_clock_hz, 10_000, 655_350_000)
        _check_range("horizontal active pixels", self.h_active, 1, 4095)
        _check_range("horizontal blanking", self.h_blanking, 1, 4095)
        _check_range("vertical active lines", self.v_active, 1, 4095)
        _check_range("vertical blanking", self.v_blanking, 1, 4095)
        _check_range("horizontal sync offset", self.h_sync_offset, 0, 1023)
        _check_range("horizontal sync width", self.h_sync_pulse_width, 0, 1023)
        _check_range("vertical sync offset", self.v_sync_offset, 0, 63)
        _check_range("vertical sync width", self.v_sync_pulse_width, 0, 63)
        _check_range("horizontal image size", self.h_image_size_mm, 0, 4095)
        _check_range("vertical image size", self.v_image_size_mm, 0, 4095)
        _check_range("horizontal border", self.h_border, 0, 255)
        _check_range("vertical border", self.v_border, 0, 255)
        _check_range("sync type", self.sync_type, 0, 3)
        if self.h_sync_offset + self.h_sync_pulse_width > self.h_blanking:
            raise ValueError("horizontal sync offset and width exceed horizontal blanking")
        if self.v_sync_offset + self.v_sync_pulse_width > self.v_blanking:
            raise ValueError("vertical sync offset and width exceed vertical blanking")

    def to_bytes(self) -> bytes:
        self._validate()
        raw = bytearray(18)
        clock_units = round(self.pixel_clock_hz / 10_000)
        _check_range("encoded pixel clock", clock_units, 1, 0xFFFF)
        raw[0] = clock_units & 0xFF
        raw[1] = clock_units >> 8

        raw[2] = self.h_active & 0xFF
        raw[3] = self.h_blanking & 0xFF
        raw[4] = (self.h_active >> 4 & 0xF0) | (self.h_blanking >> 8 & 0x0F)
        raw[5] = self.v_active & 0xFF
        raw[6] = self.v_blanking & 0xFF
        raw[7] = (self.v_active >> 4 & 0xF0) | (self.v_blanking >> 8 & 0x0F)
        raw[8] = self.h_sync_offset & 0xFF
        raw[9] = self.h_sync_pulse_width & 0xFF
        raw[10] = (self.v_sync_offset & 0x0F) << 4 | self.v_sync_pulse_width & 0x0F
        raw[11] = (
            (self.h_sync_offset >> 2 & 0xC0)
            | (self.h_sync_pulse_width >> 4 & 0x30)
            | (self.v_sync_offset >> 2 & 0x0C)
            | (self.v_sync_pulse_width >> 4 & 0x03)
        )
        raw[12] = self.h_image_size_mm & 0xFF
        raw[13] = self.v_image_size_mm & 0xFF
        raw[14] = (self.h_image_size_mm >> 4 & 0xF0) | (self.v_image_size_mm >> 8 & 0x0F)
        raw[15] = self.h_border
        raw[16] = self.v_border

        flags = 0x80 if self.interlaced else 0
        flags |= (self.sync_type & 0x03) << 3
        if self.sync_type == 3:
            flags |= 0x02 if self.h_sync_polarity else 0
            flags |= 0x04 if self.v_sync_polarity else 0
        raw[17] = flags
        return bytes(raw)

    def get_refresh_rate(self) -> float:
        h_total = self.h_active + self.h_blanking
        v_total = self.v_active + self.v_blanking
        if not h_total or not v_total:
            return 0.0
        # EDID stores one field for an interlaced timing, so this quotient is
        # already the field rate normally shown for e.g. 1080i60.
        return round(self.pixel_clock_hz / (h_total * v_total), 3)

    def __str__(self) -> str:
        display_height = self.v_active * 2 if self.interlaced else self.v_active
        suffix = "i" if self.interlaced else ""
        return (
            f"{self.h_active}x{display_height}{suffix} @ {self.get_refresh_rate():.3f} Hz "
            f"({self.pixel_clock_hz / 1_000_000:.2f} MHz)"
        )


@dataclass
class DisplayDescriptor:
    tag_type: int = 0xFC
    content: bytes = b""

    @classmethod
    def from_bytes(cls, raw: bytes) -> DisplayDescriptor | None:
        if len(raw) < 18 or raw[0:3] != b"\x00\x00\x00":
            return None
        return cls(tag_type=raw[3], content=bytes(raw[5:18]))

    def to_bytes(self) -> bytes:
        _check_range("display descriptor tag", self.tag_type, 0, 255)
        raw = bytearray(18)
        raw[3] = self.tag_type
        payload = bytes(self.content[:13])
        raw[5 : 5 + len(payload)] = payload
        if len(payload) < 13:
            if self.tag_type in (0xFC, 0xFE, 0xFF):
                if not payload or payload[-1] != 0x0A:
                    raw[5 + len(payload)] = 0x0A
                    start = 6 + len(payload)
                else:
                    start = 5 + len(payload)
                raw[start:18] = b" " * (18 - start)
        return bytes(raw)

    def get_text(self) -> str:
        if self.tag_type not in (0xFC, 0xFE, 0xFF):
            return ""
        return self.content.decode("ascii", errors="ignore").split("\n", 1)[0].strip()

    def set_text(self, text: str) -> None:
        if self.tag_type in (0xFC, 0xFE, 0xFF):
            self.content = text.encode("ascii", errors="ignore")[:13]


@dataclass
class RawDescriptor:
    raw: bytes

    def __post_init__(self) -> None:
        if len(self.raw) != 18:
            raise ValueError("a raw base descriptor must contain exactly 18 bytes")

    def to_bytes(self) -> bytes:
        return bytes(self.raw)


class CTAExtension:
    """Parsed CTA-861 extension with lossless data-block preservation."""

    def __init__(
        self,
        revision: int = 3,
        dtds: list[DetailedTiming] | None = None,
        data_blocks: list[dict] | None = None,
        underscan: bool = False,
        audio: bool = False,
        ycbcr444: bool = False,
        ycbcr422: bool = False,
        native_dtd_count: int = 0,
    ) -> None:
        self.revision = revision
        self.dtds = list(dtds or [])
        self.data_blocks = list(data_blocks or [])
        self.underscan = underscan
        self.audio = audio
        self.ycbcr444 = ycbcr444
        self.ycbcr422 = ycbcr422
        self.native_dtd_count = native_dtd_count

    @classmethod
    def from_bytes(cls, raw: bytes) -> CTAExtension | None:
        if len(raw) < EDID_BLOCK_SIZE or raw[0] != 0x02:
            return None
        raw = bytes(raw[:EDID_BLOCK_SIZE])
        if not _checksum_is_valid(raw):
            raise ValueError("invalid CTA-861 extension checksum")

        dtd_offset = raw[2]
        if 0 < dtd_offset < 4 or dtd_offset > 127:
            raise ValueError(f"invalid CTA detailed-timing offset: {dtd_offset}")
        flags = raw[3]
        data_blocks: list[dict] = []

        if dtd_offset:
            offset = 4
            while offset < dtd_offset:
                header = raw[offset]
                if header == 0:
                    break
                tag = header >> 5 & 0x07
                length = header & 0x1F
                end = offset + 1 + length
                if end > dtd_offset:
                    raise ValueError("CTA data block overlaps the detailed-timing area")
                data_blocks.append({"tag": tag, "payload": bytes(raw[offset + 1 : end])})
                offset = end

        dtds: list[DetailedTiming] = []
        if dtd_offset:
            offset = dtd_offset
            while offset + 18 <= 127:
                block = raw[offset : offset + 18]
                if block[0:2] == b"\x00\x00":
                    break
                dtd = DetailedTiming.from_bytes(block)
                if dtd is None:
                    break
                dtds.append(dtd)
                offset += 18

        return cls(
            revision=raw[1],
            dtds=dtds,
            data_blocks=data_blocks,
            underscan=bool(flags & 0x80),
            audio=bool(flags & 0x40),
            ycbcr444=bool(flags & 0x20),
            ycbcr422=bool(flags & 0x10),
            native_dtd_count=flags & 0x0F,
        )

    def to_bytes(self) -> bytes:
        _check_range("CTA revision", self.revision, 0, 255)
        _check_range("native CTA timing count", self.native_dtd_count, 0, 15)
        encoded_blocks: list[tuple[int, bytes]] = []
        data_size = 0
        for block in self.data_blocks:
            tag = _check_range("CTA data-block tag", int(block["tag"]), 0, 7)
            payload = bytes(block["payload"])
            if len(payload) > 31:
                raise ValueError("a CTA data-block payload cannot exceed 31 bytes")
            encoded_blocks.append((tag, payload))
            data_size += 1 + len(payload)

        dtd_offset = 4 + data_size
        required = dtd_offset + 18 * len(self.dtds)
        if required > 127:
            available = max(0, (127 - dtd_offset) // 18)
            raise ValueError(
                f"CTA block is full: {len(self.dtds)} detailed timings requested, "
                f"but only {available} fit with the current data blocks"
            )

        raw = bytearray(EDID_BLOCK_SIZE)
        raw[0] = 0x02
        raw[1] = self.revision
        raw[2] = dtd_offset if encoded_blocks or self.dtds else 0
        native_count = min(self.native_dtd_count, len(self.dtds))
        raw[3] = (
            (0x80 if self.underscan else 0)
            | (0x40 if self.audio else 0)
            | (0x20 if self.ycbcr444 else 0)
            | (0x10 if self.ycbcr422 else 0)
            | native_count
        )

        offset = 4
        for tag, payload in encoded_blocks:
            raw[offset] = tag << 5 | len(payload)
            raw[offset + 1 : offset + 1 + len(payload)] = payload
            offset += 1 + len(payload)
        for dtd in self.dtds:
            raw[offset : offset + 18] = dtd.to_bytes()
            offset += 18

        raw[127] = (-sum(raw[:127])) & 0xFF
        return bytes(raw)


BaseDescriptor = DetailedTiming | DisplayDescriptor | RawDescriptor
ExtensionBlock = CTAExtension | bytes | bytearray


class EDID:
    def __init__(self, raw_bytes: bytes | None = None) -> None:
        self.manufacturer_id = "SAM"
        self.product_code = 0
        self.serial_number = 0
        self.week = 1
        self.year = 2026
        self.version = 1
        self.revision = 4
        self.video_input = 0xA5
        self.width_cm = 53
        self.height_cm = 30
        self.gamma = 120
        self.features = 0xEA
        self.chromaticity = bytes(10)
        self.established_timings = bytearray(3)
        self.standard_timings: list[dict] = []
        self.descriptors: list[BaseDescriptor] = []
        self.extensions: list[ExtensionBlock] = []

        if raw_bytes is not None:
            self.parse(raw_bytes)
        else:
            self.descriptors = [
                DisplayDescriptor(0xFC, b"LCRU Monitor"),
                DisplayDescriptor(0xFE, b"LCRU Default"),
                DisplayDescriptor(0xFD, b"\x30\x55\x1e\x50\x11\x00\x0a\x20\x20\x20\x20\x20\x20"),
                DisplayDescriptor(0xFF, b"000000000000"),
            ]
            self.standard_timings = [{"width": 1920, "aspect_ratio": "16:9", "refresh_rate": 60}]

    def parse(self, raw: bytes) -> None:
        raw = bytes(raw)
        if len(raw) < EDID_BLOCK_SIZE:
            raise ValueError("EDID length must be at least 128 bytes")
        if raw[:8] != EDID_HEADER:
            raise ValueError("invalid EDID header")
        if not _checksum_is_valid(raw[:128]):
            raise ValueError("invalid EDID base-block checksum")

        extension_count = raw[126]
        expected_size = (extension_count + 1) * EDID_BLOCK_SIZE
        if len(raw) < expected_size:
            raise ValueError(
                f"EDID declares {extension_count} extension blocks but is only "
                f"{len(raw)} bytes long"
            )
        for index in range(extension_count):
            block = raw[128 + index * 128 : 256 + index * 128]
            if not _checksum_is_valid(block):
                raise ValueError(f"invalid checksum in EDID extension block {index + 1}")

        first, second = raw[8], raw[9]
        self.manufacturer_id = "".join(
            chr(value + 64)
            for value in (
                (first & 0x7C) >> 2,
                (first & 0x03) << 3 | (second & 0xE0) >> 5,
                second & 0x1F,
            )
        )
        self.product_code = int.from_bytes(raw[10:12], "little")
        self.serial_number = int.from_bytes(raw[12:16], "little")
        self.week = raw[16]
        self.year = raw[17] + 1990
        self.version = raw[18]
        self.revision = raw[19]
        self.video_input = raw[20]
        self.width_cm = raw[21]
        self.height_cm = raw[22]
        self.gamma = raw[23]
        self.features = raw[24]
        self.chromaticity = bytes(raw[25:35])
        self.established_timings = bytearray(raw[35:38])

        self.standard_timings = []
        old_aspect_encoding = self.version == 1 and self.revision < 3
        for index in range(8):
            offset = 38 + index * 2
            first, second = raw[offset], raw[offset + 1]
            if first == 0x01 and second == 0x01:
                continue
            aspect_map = {
                0: "1:1" if old_aspect_encoding else "16:10",
                1: "4:3",
                2: "5:4",
                3: "16:9",
            }
            self.standard_timings.append(
                {
                    "width": (first + 31) * 8,
                    "aspect_ratio": aspect_map[second >> 6 & 0x03],
                    "refresh_rate": (second & 0x3F) + 60,
                }
            )

        self.descriptors = []
        for index in range(4):
            offset = 54 + index * 18
            block = bytes(raw[offset : offset + 18])
            descriptor: BaseDescriptor | None = DetailedTiming.from_bytes(block)
            if descriptor is None:
                descriptor = DisplayDescriptor.from_bytes(block)
            self.descriptors.append(descriptor or RawDescriptor(block))

        self.extensions = []
        for index in range(extension_count):
            offset = 128 + index * 128
            block = bytes(raw[offset : offset + 128])
            if block[0] == 0x02:
                parsed = CTAExtension.from_bytes(block)
                self.extensions.append(parsed if parsed is not None else block)
            else:
                self.extensions.append(block)

    def _validate(self) -> None:
        if len(self.descriptors) != 4:
            raise ValueError("an EDID base block must contain exactly four descriptors")
        if len(self.extensions) > 255:
            raise ValueError("EDID supports at most 255 extension blocks")
        manufacturer = self.manufacturer_id.upper()
        if len(manufacturer) != 3 or not manufacturer.isalpha() or not manufacturer.isascii():
            raise ValueError("manufacturer ID must contain exactly three ASCII letters")
        for name, value in (
            ("product code", self.product_code),
            ("serial number", self.serial_number),
            ("week", self.week),
            ("EDID version", self.version),
            ("EDID revision", self.revision),
            ("video input", self.video_input),
            ("width", self.width_cm),
            ("height", self.height_cm),
            ("gamma", self.gamma),
            ("features", self.features),
        ):
            maximum = (
                0xFFFFFFFF
                if name == "serial number"
                else 0xFFFF
                if name == "product code"
                else 0xFF
            )
            _check_range(name, value, 0, maximum)
        if len(self.chromaticity) != 10:
            raise ValueError("chromaticity data must contain exactly 10 bytes")
        if len(self.established_timings) != 3:
            raise ValueError("established timing data must contain exactly 3 bytes")

    def compile(self) -> bytes:
        self._validate()
        raw = bytearray(EDID_BLOCK_SIZE)
        raw[:8] = EDID_HEADER
        manufacturer = self.manufacturer_id.upper()
        c1, c2, c3 = (ord(char) - 64 for char in manufacturer)
        raw[8] = (c1 & 0x1F) << 2 | (c2 & 0x18) >> 3
        raw[9] = (c2 & 0x07) << 5 | c3 & 0x1F
        raw[10:12] = self.product_code.to_bytes(2, "little")
        raw[12:16] = self.serial_number.to_bytes(4, "little")
        raw[16] = self.week
        raw[17] = max(0, min(255, self.year - 1990))
        raw[18] = self.version
        raw[19] = self.revision
        raw[20] = self.video_input
        raw[21] = self.width_cm
        raw[22] = self.height_cm
        raw[23] = self.gamma
        raw[24] = self.features
        raw[25:35] = self.chromaticity
        raw[35:38] = self.established_timings

        old_aspect_encoding = self.version == 1 and self.revision < 3
        aspect_map = {
            "1:1": 0,
            "16:10": 0,
            "4:3": 1,
            "5:4": 2,
            "16:9": 3,
        }
        for index in range(8):
            offset = 38 + index * 2
            if index >= len(self.standard_timings):
                raw[offset : offset + 2] = b"\x01\x01"
                continue
            timing = self.standard_timings[index]
            width = int(timing["width"])
            refresh = int(timing["refresh_rate"])
            aspect = timing["aspect_ratio"]
            _check_range("standard timing width", width, 256, 2288)
            if width % 8:
                raise ValueError("standard timing width must be a multiple of 8")
            _check_range("standard timing refresh rate", refresh, 60, 123)
            if aspect not in aspect_map:
                raise ValueError(f"unsupported standard timing aspect ratio: {aspect}")
            if old_aspect_encoding and aspect == "16:10":
                raise ValueError("EDID 1.2 and older encode aspect code 0 as 1:1, not 16:10")
            if not old_aspect_encoding and aspect == "1:1":
                raise ValueError("EDID 1.3 and newer encode aspect code 0 as 16:10, not 1:1")
            raw[offset] = width // 8 - 31
            raw[offset + 1] = aspect_map[aspect] << 6 | refresh - 60

        for index, descriptor in enumerate(self.descriptors):
            offset = 54 + index * 18
            if not isinstance(descriptor, (DetailedTiming, DisplayDescriptor, RawDescriptor)):
                raise ValueError(f"unsupported base descriptor type at slot {index + 1}")
            raw[offset : offset + 18] = descriptor.to_bytes()

        raw[126] = len(self.extensions)
        raw[127] = (-sum(raw[:127])) & 0xFF
        output = bytearray(raw)
        for index, extension in enumerate(self.extensions):
            if isinstance(extension, CTAExtension):
                block = extension.to_bytes()
            elif isinstance(extension, (bytes, bytearray)):
                block = bytes(extension)
                if len(block) != 128:
                    raise ValueError(
                        f"raw extension block {index + 1} must contain exactly 128 bytes"
                    )
                if not _checksum_is_valid(block):
                    raise ValueError(f"raw extension block {index + 1} has an invalid checksum")
            else:
                raise ValueError(f"unsupported extension block type at slot {index + 1}")
            output.extend(block)
        return bytes(output)

    def get_monitor_name(self) -> str:
        for descriptor in self.descriptors:
            if isinstance(descriptor, DisplayDescriptor) and descriptor.tag_type == 0xFC:
                return descriptor.get_text()
        return "Unknown"

    def set_monitor_name(self, name: str) -> None:
        for descriptor in self.descriptors:
            if isinstance(descriptor, DisplayDescriptor) and descriptor.tag_type == 0xFC:
                descriptor.set_text(name)
                return
        for index, descriptor in enumerate(self.descriptors):
            if isinstance(descriptor, DisplayDescriptor):
                self.descriptors[index] = DisplayDescriptor(
                    0xFC, name.encode("ascii", errors="ignore")[:13]
                )
                return

    def get_detailed_resolutions(self) -> list[DetailedTiming]:
        timings = [item for item in self.descriptors if isinstance(item, DetailedTiming)]
        for extension in self.extensions:
            if isinstance(extension, CTAExtension):
                timings.extend(extension.dtds)
        return timings

    def remove_extension_blocks(self) -> None:
        self.extensions = []
