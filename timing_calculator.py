"""VESA Coordinated Video Timing calculations.

The returned vertical active value is the number encoded in an EDID DTD. For
interlaced modes that is one field (half of the full-frame height supplied by the
caller). Pixel clocks are returned in Hz.
"""

from __future__ import annotations

import math

CELL_GRANULARITY = 8
MARGIN_PERCENT = 1.8
CLOCK_STEP_KHZ = 250
MIN_V_PORCH = 3
MIN_V_BACK_PORCH = 6
MIN_VSYNC_BACK_PORCH_US = 550.0
RB_MIN_VBLANK_US = 460.0


def _validate_inputs(
    h_active: int,
    v_active: int,
    refresh_rate: float,
    reduced: str,
) -> None:
    if isinstance(h_active, bool) or not isinstance(h_active, int) or h_active < 256:
        raise ValueError("horizontal active pixels must be an integer of at least 256")
    if isinstance(v_active, bool) or not isinstance(v_active, int) or v_active < 144:
        raise ValueError("vertical active lines must be an integer of at least 144")
    if not math.isfinite(refresh_rate) or not 10.0 <= refresh_rate <= 1000.0:
        raise ValueError("refresh rate must be between 10 and 1000 Hz")
    if reduced not in {"none", "v1", "v2"}:
        raise ValueError("reduced must be 'none', 'v1', or 'v2'")
    if h_active > 4095 or v_active > 8190:
        raise ValueError("the requested mode cannot be represented by an EDID 1.x DTD")


def _vertical_sync_lines(h_active: int, v_active: int) -> int:
    # CVT assigns vertical sync width from the closest common aspect ratio.
    ratios = (
        (4 / 3, 4),
        (16 / 9, 5),
        (16 / 10, 6),
        (5 / 4, 7),
        (15 / 9, 7),
    )
    aspect = h_active / v_active
    ratio, lines = min(ratios, key=lambda item: abs(aspect - item[0]))
    return lines if abs(aspect - ratio) < 0.03 else 10


def _floor_clock(clock_khz: float, step_khz: int) -> int:
    return int(math.floor(clock_khz / step_khz) * step_khz)


def calculate_cvt(
    h_active: int,
    v_active: int,
    refresh_rate: float,
    reduced: str = "none",
    interlaced: bool = False,
    margins: bool = False,
) -> dict:
    """Calculate CVT, CVT-RB v1, or CVT-RB v2 timings.

    ``v_active`` is the visible full-frame height users expect (1080 for 1080i).
    ``refresh_rate`` is the displayed field rate for interlaced modes (60 for
    1080i60), matching common EDID tooling.
    """

    _validate_inputs(h_active, v_active, refresh_rate, reduced)
    h_active_rnd = h_active // CELL_GRANULARITY * CELL_GRANULARITY
    v_field_active = v_active // 2 if interlaced else v_active
    if v_field_active < 1:
        raise ValueError("interlaced mode has no active field lines")

    h_margin = 0
    v_margin = 0
    if margins:
        h_margin = (
            math.floor(h_active_rnd * MARGIN_PERCENT / 100 / CELL_GRANULARITY) * CELL_GRANULARITY
        )
        v_margin = math.floor(v_field_active * MARGIN_PERCENT / 100)

    h_visible = h_active_rnd + 2 * h_margin
    v_visible = v_field_active + 2 * v_margin
    interlace_half_line = 0.5 if interlaced else 0.0
    v_sync = _vertical_sync_lines(h_active_rnd, v_active)

    if reduced == "v1":
        h_blank = 160
        h_sync = 32
        h_front_porch = 48
        h_back_porch = 80
        v_sync = max(1, v_sync)
        v_front_porch = 3

        h_period_us = (1_000_000 / refresh_rate - RB_MIN_VBLANK_US) / (
            v_visible + interlace_half_line
        )
        if h_period_us <= 0:
            raise ValueError("refresh rate is too high for CVT-RB v1")
        v_blank = math.floor(RB_MIN_VBLANK_US / h_period_us) + 1
        v_blank = max(v_blank, v_front_porch + v_sync + MIN_V_BACK_PORCH)
        v_back_porch = v_blank - v_front_porch - v_sync
        h_total = h_visible + h_blank
        pixel_clock_khz = _floor_clock(h_total * 1000 / h_period_us, CLOCK_STEP_KHZ)
        h_sync_polarity = True
        v_sync_polarity = False

    elif reduced == "v2":
        h_blank = 80
        h_sync = 32
        h_front_porch = 8
        h_back_porch = 40
        v_sync = 8
        v_back_porch = 6

        h_period_us = (1_000_000 / refresh_rate - RB_MIN_VBLANK_US) / (
            v_visible + interlace_half_line
        )
        if h_period_us <= 0:
            raise ValueError("refresh rate is too high for CVT-RB v2")
        v_blank = math.floor(RB_MIN_VBLANK_US / h_period_us) + 1
        v_blank = max(v_blank, v_sync + v_back_porch + 1)
        v_front_porch = v_blank - v_sync - v_back_porch
        h_total = h_visible + h_blank
        v_total = v_visible + v_blank + interlace_half_line
        # RBv2 uses 1 kHz granularity and targets the requested refresh exactly.
        pixel_clock_khz = round(h_total * v_total * refresh_rate / 1000)
        h_sync_polarity = True
        v_sync_polarity = False

    else:
        h_period_us = (1_000_000 / refresh_rate - MIN_VSYNC_BACK_PORCH_US) / (
            v_visible + MIN_V_PORCH + interlace_half_line
        )
        if h_period_us <= 0:
            raise ValueError("refresh rate is too high for standard CVT")

        v_sync_back_porch = math.floor(MIN_VSYNC_BACK_PORCH_US / h_period_us) + 1
        v_sync_back_porch = max(v_sync_back_porch, v_sync + MIN_V_BACK_PORCH)
        v_front_porch = MIN_V_PORCH
        v_back_porch = v_sync_back_porch - v_sync
        v_blank = v_front_porch + v_sync_back_porch

        c_prime = 30.0
        m_prime = 300.0
        ideal_duty_cycle = max(20.0, c_prime - m_prime * h_period_us / 1000)
        h_blank = math.floor(
            h_visible * ideal_duty_cycle / (100 - ideal_duty_cycle) / (2 * CELL_GRANULARITY)
        ) * (2 * CELL_GRANULARITY)
        h_total = h_visible + h_blank
        h_sync = math.floor(h_total * 0.08 / CELL_GRANULARITY) * CELL_GRANULARITY
        h_front_porch = h_blank // 2 - h_sync
        h_back_porch = h_blank - h_sync - h_front_porch
        pixel_clock_khz = _floor_clock(h_total * 1000 / h_period_us, CLOCK_STEP_KHZ)
        h_sync_polarity = False
        v_sync_polarity = True

    if pixel_clock_khz < 10 or pixel_clock_khz > 655_350:
        raise ValueError(
            "the calculated pixel clock is outside the 10 kHz–655.35 MHz EDID DTD range"
        )

    return {
        "pixel_clock": pixel_clock_khz * 1000,
        "h_active": h_visible,
        "h_front_porch": h_front_porch,
        "h_sync_width": h_sync,
        "h_back_porch": h_back_porch,
        "v_active": v_visible,
        "v_front_porch": v_front_porch,
        "v_sync_width": v_sync,
        "v_back_porch": v_back_porch,
        "h_sync_polarity": h_sync_polarity,
        "v_sync_polarity": v_sync_polarity,
        "interlaced": interlaced,
        "refresh_rate": refresh_rate,
    }
