from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
)

from edid_parser import DetailedTiming
from timing_calculator import calculate_cvt


class TimingDialog(QDialog):
    """Safe detailed-timing editor with full-frame interlace semantics."""

    def __init__(self, parent=None, dtd: DetailedTiming | None = None):
        super().__init__(parent)
        self.setWindowTitle("Detailed resolution")
        self.setMinimumWidth(560)
        self.is_new = dtd is None
        self.dtd = dtd or DetailedTiming(
            pixel_clock_hz=138_500_000,
            h_active=1920,
            h_blanking=160,
            h_sync_offset=48,
            h_sync_pulse_width=32,
            v_active=1080,
            v_blanking=31,
            v_sync_offset=3,
            v_sync_pulse_width=5,
            sync_type=3,
            h_sync_polarity=True,
            v_sync_polarity=False,
        )
        self._build_ui()
        self._load_dtd()
        if self.is_new:
            self.refresh_spin.blockSignals(True)
            self.refresh_spin.setValue(60.0)
            self.refresh_spin.blockSignals(False)
        self.standard_combo.setCurrentIndex(2 if self.is_new else 0)
        self._on_standard_changed(self.standard_combo.currentIndex())

    @staticmethod
    def _spin(minimum: int, maximum: int, step: int = 1) -> QSpinBox:
        widget = QSpinBox()
        widget.setRange(minimum, maximum)
        widget.setSingleStep(step)
        widget.setAccelerated(True)
        return widget

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        intro = QLabel(
            "Create a timing that fits the EDID 1.x descriptor limits. "
            "For interlaced modes, enter the full visible height (for example 1080)."
        )
        intro.setObjectName("dialogHint")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        mode_group = QGroupBox("Mode")
        mode_form = QFormLayout(mode_group)
        self.standard_combo = QComboBox()
        self.standard_combo.addItems(["Manual", "CVT", "CVT-RB v1", "CVT-RB v2"])
        self.standard_combo.currentIndexChanged.connect(self._on_standard_changed)
        mode_form.addRow("Timing standard", self.standard_combo)

        size_row = QHBoxLayout()
        self.h_active_spin = self._spin(256, 4095, 8)
        self.v_active_spin = self._spin(144, 4095)
        size_row.addWidget(self.h_active_spin)
        size_row.addWidget(QLabel("×"))
        size_row.addWidget(self.v_active_spin)
        mode_form.addRow("Visible resolution", size_row)

        self.refresh_spin = QDoubleSpinBox()
        self.refresh_spin.setRange(10.0, 480.0)
        self.refresh_spin.setDecimals(3)
        self.refresh_spin.setSuffix(" Hz")
        mode_form.addRow("Refresh / field rate", self.refresh_spin)

        option_row = QHBoxLayout()
        self.interlaced_check = QCheckBox("Interlaced")
        self.margins_check = QCheckBox("CVT margins")
        option_row.addWidget(self.interlaced_check)
        option_row.addWidget(self.margins_check)
        option_row.addStretch()
        mode_form.addRow("Options", option_row)
        layout.addWidget(mode_group)

        timing_group = QGroupBox("Blanking and synchronization")
        grid = QGridLayout(timing_group)
        grid.addWidget(QLabel("Horizontal"), 0, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(QLabel("Vertical / field"), 0, 2, Qt.AlignmentFlag.AlignCenter)

        self.h_fp_spin = self._spin(0, 1023)
        self.v_fp_spin = self._spin(0, 63)
        self.h_sw_spin = self._spin(1, 1023)
        self.v_sw_spin = self._spin(1, 63)
        self.h_bp_spin = self._spin(0, 4095)
        self.v_bp_spin = self._spin(0, 4095)
        rows = (
            ("Front porch", self.h_fp_spin, self.v_fp_spin),
            ("Sync width", self.h_sw_spin, self.v_sw_spin),
            ("Back porch", self.h_bp_spin, self.v_bp_spin),
        )
        for row, (label, horizontal, vertical) in enumerate(rows, start=1):
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(horizontal, row, 1)
            grid.addWidget(vertical, row, 2)

        self.h_active_label = QLabel("—")
        self.v_active_label = QLabel("—")
        self.h_total_label = QLabel("—")
        self.v_total_label = QLabel("—")
        grid.addWidget(QLabel("Encoded active"), 4, 0)
        grid.addWidget(self.h_active_label, 4, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(self.v_active_label, 4, 2, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(QLabel("Total"), 5, 0)
        grid.addWidget(self.h_total_label, 5, 1, Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(self.v_total_label, 5, 2, Qt.AlignmentFlag.AlignCenter)

        self.h_sync_plus = QCheckBox("Positive HSync")
        self.v_sync_plus = QCheckBox("Positive VSync")
        grid.addWidget(self.h_sync_plus, 6, 1)
        grid.addWidget(self.v_sync_plus, 6, 2)
        layout.addWidget(timing_group)

        clock_group = QGroupBox("Pixel clock")
        clock_layout = QFormLayout(clock_group)
        self.pixel_clock_spin = QDoubleSpinBox()
        self.pixel_clock_spin.setRange(0.01, 655.35)
        self.pixel_clock_spin.setDecimals(4)
        self.pixel_clock_spin.setSuffix(" MHz")
        clock_layout.addRow("Clock", self.pixel_clock_spin)
        self.actual_rate_label = QLabel("—")
        self.actual_rate_label.setObjectName("accentValue")
        clock_layout.addRow("Encoded refresh", self.actual_rate_label)
        layout.addWidget(clock_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        for widget in (
            self.h_active_spin,
            self.v_active_spin,
            self.refresh_spin,
            self.interlaced_check,
            self.margins_check,
        ):
            if isinstance(widget, QCheckBox):
                widget.stateChanged.connect(self._active_changed)
            else:
                widget.valueChanged.connect(self._active_changed)
        for widget in (
            self.h_fp_spin,
            self.v_fp_spin,
            self.h_sw_spin,
            self.v_sw_spin,
            self.h_bp_spin,
            self.v_bp_spin,
            self.pixel_clock_spin,
        ):
            widget.valueChanged.connect(self._update_totals)

    def _load_dtd(self) -> None:
        widgets = (
            self.h_active_spin,
            self.v_active_spin,
            self.refresh_spin,
            self.interlaced_check,
            self.h_fp_spin,
            self.v_fp_spin,
            self.h_sw_spin,
            self.v_sw_spin,
            self.h_bp_spin,
            self.v_bp_spin,
            self.pixel_clock_spin,
            self.h_sync_plus,
            self.v_sync_plus,
        )
        for widget in widgets:
            widget.blockSignals(True)
        self.h_active_spin.setValue(self.dtd.h_active)
        display_height = self.dtd.v_active * 2 if self.dtd.interlaced else self.dtd.v_active
        self.v_active_spin.setValue(display_height)
        self.refresh_spin.setValue(self.dtd.get_refresh_rate())
        self.interlaced_check.setChecked(self.dtd.interlaced)
        self.h_fp_spin.setValue(self.dtd.h_sync_offset)
        self.h_sw_spin.setValue(self.dtd.h_sync_pulse_width)
        self.h_bp_spin.setValue(
            max(0, self.dtd.h_blanking - self.dtd.h_sync_offset - self.dtd.h_sync_pulse_width)
        )
        self.v_fp_spin.setValue(self.dtd.v_sync_offset)
        self.v_sw_spin.setValue(self.dtd.v_sync_pulse_width)
        self.v_bp_spin.setValue(
            max(0, self.dtd.v_blanking - self.dtd.v_sync_offset - self.dtd.v_sync_pulse_width)
        )
        self.pixel_clock_spin.setValue(self.dtd.pixel_clock_hz / 1_000_000)
        self.h_sync_plus.setChecked(self.dtd.h_sync_polarity)
        self.v_sync_plus.setChecked(self.dtd.v_sync_polarity)
        for widget in widgets:
            widget.blockSignals(False)
        self._update_totals()

    def _selected_standard(self) -> str:
        return {0: "manual", 1: "none", 2: "v1", 3: "v2"}[self.standard_combo.currentIndex()]

    def _on_standard_changed(self, _index: int) -> None:
        manual = self._selected_standard() == "manual"
        for widget in (
            self.h_fp_spin,
            self.v_fp_spin,
            self.h_sw_spin,
            self.v_sw_spin,
            self.h_bp_spin,
            self.v_bp_spin,
            self.h_sync_plus,
            self.v_sync_plus,
            self.pixel_clock_spin,
        ):
            widget.setEnabled(manual)
        self.margins_check.setEnabled(not manual)
        if manual:
            self._update_totals()
        else:
            self._update_calculations()

    def _active_changed(self, *_args) -> None:
        if self._selected_standard() == "manual":
            self._update_totals()
        else:
            self._update_calculations()

    def _update_calculations(self) -> None:
        try:
            result = calculate_cvt(
                self.h_active_spin.value(),
                self.v_active_spin.value(),
                self.refresh_spin.value(),
                reduced=self._selected_standard(),
                interlaced=self.interlaced_check.isChecked(),
                margins=self.margins_check.isChecked(),
            )
        except ValueError as error:
            self.actual_rate_label.setText(str(error))
            return

        pairs = (
            (self.h_fp_spin, result["h_front_porch"]),
            (self.h_sw_spin, result["h_sync_width"]),
            (self.h_bp_spin, result["h_back_porch"]),
            (self.v_fp_spin, result["v_front_porch"]),
            (self.v_sw_spin, result["v_sync_width"]),
            (self.v_bp_spin, result["v_back_porch"]),
            (self.pixel_clock_spin, result["pixel_clock"] / 1_000_000),
        )
        for widget, value in pairs:
            widget.blockSignals(True)
            widget.setValue(value)
            widget.blockSignals(False)
        self.h_sync_plus.setChecked(result["h_sync_polarity"])
        self.v_sync_plus.setChecked(result["v_sync_polarity"])
        if self.h_active_spin.value() != result["h_active"]:
            self.h_active_spin.blockSignals(True)
            self.h_active_spin.setValue(result["h_active"])
            self.h_active_spin.blockSignals(False)
        self._update_totals()

    def _encoded_vertical_active(self) -> int:
        value = self.v_active_spin.value()
        return value // 2 if self.interlaced_check.isChecked() else value

    def _update_totals(self, *_args) -> None:
        h_active = self.h_active_spin.value()
        v_active = self._encoded_vertical_active()
        h_blank = self.h_fp_spin.value() + self.h_sw_spin.value() + self.h_bp_spin.value()
        v_blank = self.v_fp_spin.value() + self.v_sw_spin.value() + self.v_bp_spin.value()
        h_total = h_active + h_blank
        v_total = v_active + v_blank
        self.h_active_label.setText(str(h_active))
        self.v_active_label.setText(str(v_active))
        self.h_total_label.setText(str(h_total))
        self.v_total_label.setText(str(v_total))
        rate = self.pixel_clock_spin.value() * 1_000_000 / (h_total * v_total)
        self.actual_rate_label.setText(f"{rate:.3f} Hz")
        if self._selected_standard() == "manual":
            self.refresh_spin.blockSignals(True)
            self.refresh_spin.setValue(rate)
            self.refresh_spin.blockSignals(False)

    def get_result(self) -> DetailedTiming:
        h_fp = self.h_fp_spin.value()
        h_sync = self.h_sw_spin.value()
        h_back = self.h_bp_spin.value()
        v_fp = self.v_fp_spin.value()
        v_sync = self.v_sw_spin.value()
        v_back = self.v_bp_spin.value()
        return DetailedTiming(
            pixel_clock_hz=round(self.pixel_clock_spin.value() * 1_000_000),
            h_active=self.h_active_spin.value(),
            h_blanking=h_fp + h_sync + h_back,
            h_sync_offset=h_fp,
            h_sync_pulse_width=h_sync,
            v_active=self._encoded_vertical_active(),
            v_blanking=v_fp + v_sync + v_back,
            v_sync_offset=v_fp,
            v_sync_pulse_width=v_sync,
            h_image_size_mm=self.dtd.h_image_size_mm,
            v_image_size_mm=self.dtd.v_image_size_mm,
            h_border=self.dtd.h_border,
            v_border=self.dtd.v_border,
            interlaced=self.interlaced_check.isChecked(),
            sync_type=3,
            h_sync_polarity=self.h_sync_plus.isChecked(),
            v_sync_polarity=self.v_sync_plus.isChecked(),
        )

    def _validate_and_accept(self) -> None:
        try:
            self.get_result().to_bytes()
        except ValueError as error:
            QMessageBox.warning(self, "Timing cannot be encoded", str(error))
            return
        self.accept()
