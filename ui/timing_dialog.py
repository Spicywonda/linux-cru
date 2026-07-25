from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, 
                             QLabel, QComboBox, QCheckBox, QPushButton, 
                             QGroupBox, QSpinBox, QDoubleSpinBox, QMessageBox)
from PySide6.QtCore import Qt
from timing_calculator import calculate_cvt
from edid_parser import DetailedTiming

class TimingDialog(QDialog):
    def __init__(self, parent=None, dtd=None):
        super().__init__(parent)
        self.setWindowTitle("Detailed Resolution")
        self.resize(480, 500)
        
        self.dtd = dtd if dtd is not None else DetailedTiming(
            pixel_clock_hz=148500000,
            h_active=1920, h_blanking=280, h_sync_offset=88, h_sync_pulse_width=44,
            v_active=1080, v_blanking=45, v_sync_offset=4, v_sync_pulse_width=5,
            sync_type=3, h_sync_polarity=True, v_sync_polarity=True
        )
        
        self.init_ui()
        self.load_dtd_data()
        self.update_calculations()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        
        # Timing standard selection
        standard_layout = QHBoxLayout()
        standard_layout.addWidget(QLabel("Timing Standard:"))
        self.standard_combo = QComboBox()
        self.standard_combo.addItems([
            "Manual", 
            "CVT Standard (CRT)", 
            "CVT-RB (Reduced Blanking v1)", 
            "CVT-RBv2 (Reduced Blanking v2)"
        ])
        # Default to CVT-RB as it's the standard for modern LCDs
        self.standard_combo.setCurrentIndex(2) 
        self.standard_combo.currentIndexChanged.connect(self.on_standard_changed)
        standard_layout.addWidget(self.standard_combo)
        main_layout.addLayout(standard_layout)
        
        # Grid layout for active inputs
        active_group = QGroupBox("Active parameters")
        active_layout = QGridLayout(active_group)
        
        active_layout.addWidget(QLabel("Horizontal Active:"), 0, 0)
        self.h_active_spin = QSpinBox()
        self.h_active_spin.setRange(256, 7680)
        self.h_active_spin.valueChanged.connect(self.on_active_changed)
        active_layout.addWidget(self.h_active_spin, 0, 1)
        active_layout.addWidget(QLabel("pixels"), 0, 2)
        
        active_layout.addWidget(QLabel("Vertical Active:"), 1, 0)
        self.v_active_spin = QSpinBox()
        self.v_active_spin.setRange(144, 4320)
        self.v_active_spin.valueChanged.connect(self.on_active_changed)
        active_layout.addWidget(self.v_active_spin, 1, 1)
        active_layout.addWidget(QLabel("lines"), 1, 2)
        
        active_layout.addWidget(QLabel("Refresh Rate:"), 2, 0)
        self.refresh_spin = QDoubleSpinBox()
        self.refresh_spin.setRange(24.0, 480.0)
        self.refresh_spin.setDecimals(3)
        self.refresh_spin.valueChanged.connect(self.on_active_changed)
        active_layout.addWidget(self.refresh_spin, 2, 1)
        active_layout.addWidget(QLabel("Hz"), 2, 2)
        
        main_layout.addWidget(active_group)
        
        # Detailed timings inputs
        timings_group = QGroupBox("Detailed Timings")
        timings_layout = QGridLayout(timings_group)
        
        # Headers
        timings_layout.addWidget(QLabel("Horizontal"), 0, 1, Qt.AlignmentFlag.AlignCenter)
        timings_layout.addWidget(QLabel("Vertical"), 0, 2, Qt.AlignmentFlag.AlignCenter)
        
        # Active (Read Only / Linked)
        timings_layout.addWidget(QLabel("Active:"), 1, 0)
        self.h_act_label = QLabel("0")
        self.v_act_label = QLabel("0")
        timings_layout.addWidget(self.h_act_label, 1, 1, Qt.AlignmentFlag.AlignCenter)
        timings_layout.addWidget(self.v_act_label, 1, 2, Qt.AlignmentFlag.AlignCenter)
        
        # Front Porch
        timings_layout.addWidget(QLabel("Front Porch:"), 2, 0)
        self.h_fp_spin = QSpinBox()
        self.h_fp_spin.setRange(1, 1023)
        self.h_fp_spin.valueChanged.connect(self.update_totals)
        self.v_fp_spin = QSpinBox()
        self.v_fp_spin.setRange(1, 255)
        self.v_fp_spin.valueChanged.connect(self.update_totals)
        timings_layout.addWidget(self.h_fp_spin, 2, 1)
        timings_layout.addWidget(self.v_fp_spin, 2, 2)
        
        # Sync Width
        timings_layout.addWidget(QLabel("Sync Width:"), 3, 0)
        self.h_sw_spin = QSpinBox()
        self.h_sw_spin.setRange(1, 255)
        self.h_sw_spin.valueChanged.connect(self.update_totals)
        self.v_sw_spin = QSpinBox()
        self.v_sw_spin.setRange(1, 31)
        self.v_sw_spin.valueChanged.connect(self.update_totals)
        timings_layout.addWidget(self.h_sw_spin, 3, 1)
        timings_layout.addWidget(self.v_sw_spin, 3, 2)
        
        # Back Porch
        timings_layout.addWidget(QLabel("Back Porch:"), 4, 0)
        self.h_bp_spin = QSpinBox()
        self.h_bp_spin.setRange(1, 1023)
        self.h_bp_spin.valueChanged.connect(self.update_totals)
        self.v_bp_spin = QSpinBox()
        self.v_bp_spin.setRange(1, 255)
        self.v_bp_spin.valueChanged.connect(self.update_totals)
        timings_layout.addWidget(self.h_bp_spin, 4, 1)
        timings_layout.addWidget(self.v_bp_spin, 4, 2)
        
        # Blanking (Read Only)
        timings_layout.addWidget(QLabel("Blanking:"), 5, 0)
        self.h_blank_label = QLabel("0")
        self.v_blank_label = QLabel("0")
        timings_layout.addWidget(self.h_blank_label, 5, 1, Qt.AlignmentFlag.AlignCenter)
        timings_layout.addWidget(self.v_blank_label, 5, 2, Qt.AlignmentFlag.AlignCenter)
        
        # Total (Read Only)
        timings_layout.addWidget(QLabel("Total:"), 6, 0)
        self.h_tot_label = QLabel("0")
        self.v_tot_label = QLabel("0")
        timings_layout.addWidget(self.h_tot_label, 6, 1, Qt.AlignmentFlag.AlignCenter)
        timings_layout.addWidget(self.v_tot_label, 6, 2, Qt.AlignmentFlag.AlignCenter)
        
        # Sync Polarity
        timings_layout.addWidget(QLabel("Sync Polarity:"), 7, 0)
        self.h_sync_plus = QCheckBox("+")
        self.v_sync_plus = QCheckBox("+")
        timings_layout.addWidget(self.h_sync_plus, 7, 1, Qt.AlignmentFlag.AlignCenter)
        timings_layout.addWidget(self.v_sync_plus, 7, 2, Qt.AlignmentFlag.AlignCenter)
        
        main_layout.addWidget(timings_group)
        
        # Pixel Clock and Options
        options_layout = QHBoxLayout()
        options_layout.addWidget(QLabel("Pixel Clock:"))
        self.pixel_clock_spin = QDoubleSpinBox()
        self.pixel_clock_spin.setRange(1.0, 2000.0)
        self.pixel_clock_spin.setDecimals(4)
        self.pixel_clock_spin.setSuffix(" MHz")
        options_layout.addWidget(self.pixel_clock_spin)
        
        self.interlaced_check = QCheckBox("Interlaced")
        self.interlaced_check.stateChanged.connect(self.on_active_changed)
        options_layout.addWidget(self.interlaced_check)
        
        main_layout.addLayout(options_layout)
        
        # Dialog buttons
        buttons_layout = QHBoxLayout()
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        
        buttons_layout.addStretch()
        buttons_layout.addWidget(ok_btn)
        buttons_layout.addWidget(cancel_btn)
        main_layout.addLayout(buttons_layout)

    def load_dtd_data(self):
        # Prevent triggers during load
        self.h_active_spin.blockSignals(True)
        self.v_active_spin.blockSignals(True)
        self.refresh_spin.blockSignals(True)
        
        self.h_active_spin.setValue(self.dtd.h_active)
        self.v_active_spin.setValue(self.dtd.v_active)
        self.refresh_spin.setValue(self.dtd.get_refresh_rate())
        
        self.h_fp_spin.setValue(self.dtd.h_sync_offset)
        self.h_sw_spin.setValue(self.dtd.h_sync_pulse_width)
        self.h_bp_spin.setValue(self.dtd.h_blanking - self.dtd.h_sync_offset - self.dtd.h_sync_pulse_width)
        
        self.v_fp_spin.setValue(self.dtd.v_sync_offset)
        self.v_sw_spin.setValue(self.dtd.v_sync_pulse_width)
        self.v_bp_spin.setValue(self.dtd.v_blanking - self.dtd.v_sync_offset - self.dtd.v_sync_pulse_width)
        
        self.h_sync_plus.setChecked(self.dtd.h_sync_polarity)
        self.v_sync_plus.setChecked(self.dtd.v_sync_polarity)
        self.interlaced_check.setChecked(self.dtd.interlaced)
        
        self.pixel_clock_spin.setValue(self.dtd.pixel_clock_hz / 1000000.0)
        
        self.h_active_spin.blockSignals(False)
        self.v_active_spin.blockSignals(False)
        self.refresh_spin.blockSignals(False)

    def get_selected_standard(self):
        idx = self.standard_combo.currentIndex()
        if idx == 1:
            return 'none' # standard CVT
        elif idx == 2:
            return 'v1' # CVT-RB
        elif idx == 3:
            return 'v2' # CVT-RBv2
        return 'manual'

    def on_standard_changed(self, idx):
        is_manual = (idx == 0)
        self.h_fp_spin.setEnabled(is_manual)
        self.h_sw_spin.setEnabled(is_manual)
        self.h_bp_spin.setEnabled(is_manual)
        self.v_fp_spin.setEnabled(is_manual)
        self.v_sw_spin.setEnabled(is_manual)
        self.v_bp_spin.setEnabled(is_manual)
        self.h_sync_plus.setEnabled(is_manual)
        self.v_sync_plus.setEnabled(is_manual)
        self.pixel_clock_spin.setEnabled(is_manual)
        
        if not is_manual:
            self.update_calculations()

    def on_active_changed(self):
        if self.get_selected_standard() != 'manual':
            self.update_calculations()
        else:
            self.update_totals()

    def update_calculations(self):
        std = self.get_selected_standard()
        if std == 'manual':
            return
            
        h_act = self.h_active_spin.value()
        v_act = self.v_active_spin.value()
        refresh = self.refresh_spin.value()
        interlaced = self.interlaced_check.isChecked()
        
        try:
            res = calculate_cvt(h_act, v_act, refresh, reduced=std, interlaced=interlaced)
            
            # Populate fields
            self.h_fp_spin.blockSignals(True)
            self.h_sw_spin.blockSignals(True)
            self.h_bp_spin.blockSignals(True)
            self.v_fp_spin.blockSignals(True)
            self.v_sw_spin.blockSignals(True)
            self.v_bp_spin.blockSignals(True)
            
            self.h_fp_spin.setValue(res['h_front_porch'])
            self.h_sw_spin.setValue(res['h_sync_width'])
            self.h_bp_spin.setValue(res['h_back_porch'])
            
            self.v_fp_spin.setValue(res['v_front_porch'])
            self.v_sw_spin.setValue(res['v_sync_width'])
            self.v_bp_spin.setValue(res['v_back_porch'])
            
            self.h_sync_plus.setChecked(res['h_sync_polarity'])
            self.v_sync_plus.setChecked(res['v_sync_polarity'])
            self.pixel_clock_spin.setValue(res['pixel_clock'] / 1000000.0)
            
            self.h_fp_spin.blockSignals(False)
            self.h_sw_spin.blockSignals(False)
            self.h_bp_spin.blockSignals(False)
            self.v_fp_spin.blockSignals(False)
            self.v_sw_spin.blockSignals(False)
            self.v_bp_spin.blockSignals(False)
            
            self.update_totals()
        except Exception as e:
            QMessageBox.critical(self, "Calculation Error", f"Error calculating CVT timings:\n{str(e)}")

    def update_totals(self):
        h_act = self.h_active_spin.value()
        v_act = self.v_active_spin.value()
        
        h_fp = self.h_fp_spin.value()
        h_sw = self.h_sw_spin.value()
        h_bp = self.h_bp_spin.value()
        
        v_fp = self.v_fp_spin.value()
        v_sw = self.v_sw_spin.value()
        v_bp = self.v_bp_spin.value()
        
        h_blank = h_fp + h_sw + h_bp
        v_blank = v_fp + v_sw + v_bp
        
        h_total = h_act + h_blank
        v_total = v_act + v_blank
        
        self.h_act_label.setText(str(h_act))
        self.v_act_label.setText(str(v_act))
        self.h_blank_label.setText(str(h_blank))
        self.v_blank_label.setText(str(v_blank))
        self.h_tot_label.setText(str(h_total))
        self.v_tot_label.setText(str(v_total))
        
        # In manual mode, calculate the resulting refresh rate and show it
        if self.get_selected_standard() == 'manual':
            clock_hz = self.pixel_clock_spin.value() * 1000000.0
            if h_total > 0 and v_total > 0:
                hz = clock_hz / (h_total * v_total)
                if self.interlaced_check.isChecked():
                    hz *= 2.0
                self.refresh_spin.blockSignals(True)
                self.refresh_spin.setValue(hz)
                self.refresh_spin.blockSignals(False)

    def get_result(self):
        h_act = self.h_active_spin.value()
        h_fp = self.h_fp_spin.value()
        h_sw = self.h_sw_spin.value()
        h_bp = self.h_bp_spin.value()
        h_blank = h_fp + h_sw + h_bp
        
        v_act = self.v_active_spin.value()
        v_fp = self.v_fp_spin.value()
        v_sw = self.v_sw_spin.value()
        v_bp = self.v_bp_spin.value()
        v_blank = v_fp + v_sw + v_bp
        
        return DetailedTiming(
            pixel_clock_hz=int(self.pixel_clock_spin.value() * 1000000),
            h_active=h_act,
            h_blanking=h_blank,
            h_sync_offset=h_fp,
            h_sync_pulse_width=h_sw,
            v_active=v_act,
            v_blanking=v_blank,
            v_sync_offset=v_fp,
            v_sync_pulse_width=v_sw,
            h_image_size_mm=self.dtd.h_image_size_mm,
            v_image_size_mm=self.dtd.v_image_size_mm,
            h_border=self.dtd.h_border,
            v_border=self.dtd.v_border,
            interlaced=self.interlaced_check.isChecked(),
            sync_type=3, # digital separate
            h_sync_polarity=self.h_sync_plus.isChecked(),
            v_sync_polarity=self.v_sync_plus.isChecked()
        )
