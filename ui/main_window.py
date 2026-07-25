import os
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QGridLayout, QLabel, QComboBox, QCheckBox, 
                             QPushButton, QGroupBox, QListWidget, QListWidgetItem, 
                             QFileDialog, QMessageBox, QDialog, QSpinBox, 
                             QDialogButtonBox)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont

import system_utils
from edid_parser import EDID, DetailedTiming, DisplayDescriptor, CTAExtension
from ui.timing_dialog import TimingDialog
from ui.extension_dialog import ExtensionDialog
from ui.apply_wizard import ApplyWizard

class StandardResDialog(QDialog):
    """Simple dialog to add/edit standard resolutions."""
    def __init__(self, parent=None, width=1920, aspect='16:9', rate=60):
        super().__init__(parent)
        self.setWindowTitle("Standard Resolution")
        self.resize(300, 180)
        
        layout = QVBoxLayout(self)
        grid = QGridLayout()
        
        grid.addWidget(QLabel("Width:"), 0, 0)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(256, 7680)
        self.width_spin.setValue(width)
        # Standard resolution width must be multiple of 8
        self.width_spin.setSingleStep(8)
        grid.addWidget(self.width_spin, 0, 1)
        
        grid.addWidget(QLabel("Aspect Ratio:"), 1, 0)
        self.aspect_combo = QComboBox()
        self.aspect_combo.addItems(['16:10', '4:3', '5:4', '16:9'])
        self.aspect_combo.setCurrentText(aspect)
        grid.addWidget(self.aspect_combo, 1, 1)
        
        grid.addWidget(QLabel("Refresh Rate:"), 2, 0)
        self.rate_spin = QSpinBox()
        self.rate_spin.setRange(60, 123)
        self.rate_spin.setValue(rate)
        grid.addWidget(self.rate_spin, 2, 1)
        
        layout.addLayout(grid)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def get_result(self):
        # Round width to multiple of 8
        w = int(round(self.width_spin.value() / 8.0) * 8)
        return {
            'width': w,
            'aspect_ratio': self.aspect_combo.currentText(),
            'refresh_rate': self.rate_spin.value()
        }


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LCRU - Linux Custom Resolution Utility")
        self.resize(750, 680)
        
        self.monitors = []
        self.current_monitor = None
        self.edid = None
        
        self.init_ui()
        self.apply_dark_theme()
        self.refresh_monitors()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # 1. Top Bar: Monitor Selection
        top_layout = QHBoxLayout()
        top_layout.addWidget(QLabel("Monitor / Connector:"))
        self.monitor_combo = QComboBox()
        self.monitor_combo.currentIndexChanged.connect(self.on_monitor_changed)
        top_layout.addWidget(self.monitor_combo, 1)
        
        self.import_btn = QPushButton("Import...")
        self.import_btn.clicked.connect(self.import_edid)
        self.export_btn = QPushButton("Export...")
        self.export_btn.clicked.connect(self.export_edid)
        self.reset_btn = QPushButton("Reset")
        self.reset_btn.clicked.connect(self.reset_edid)
        
        top_layout.addWidget(self.import_btn)
        top_layout.addWidget(self.export_btn)
        top_layout.addWidget(self.reset_btn)
        
        main_layout.addLayout(top_layout)
        
        # Monitor detail info label
        self.monitor_info_label = QLabel("No monitor selected")
        self.monitor_info_label.setStyleSheet("color: #aaaaaa; font-style: italic; margin-bottom: 5px;")
        main_layout.addWidget(self.monitor_info_label)
        
        # 2. Main Columns Layout
        columns_layout = QHBoxLayout()
        
        # LEFT COLUMN
        left_layout = QVBoxLayout()
        
        # Left Group 1: Detailed Resolutions
        detailed_group = QGroupBox("Detailed resolutions (active base block)")
        detailed_layout = QHBoxLayout(detailed_group)
        self.detailed_list = QListWidget()
        self.detailed_list.itemDoubleClicked.connect(self.edit_detailed_res)
        detailed_layout.addWidget(self.detailed_list)
        
        det_btn_layout = QVBoxLayout()
        self.det_add_btn = QPushButton("Add...")
        self.det_add_btn.clicked.connect(self.add_detailed_res)
        self.det_edit_btn = QPushButton("Edit...")
        self.det_edit_btn.clicked.connect(self.edit_detailed_res)
        self.det_delete_btn = QPushButton("Delete")
        self.det_delete_btn.clicked.connect(self.delete_detailed_res)
        
        det_btn_layout.addWidget(self.det_add_btn)
        det_btn_layout.addWidget(self.det_edit_btn)
        det_btn_layout.addWidget(self.det_delete_btn)
        det_btn_layout.addStretch()
        detailed_layout.addLayout(det_btn_layout)
        
        left_layout.addWidget(detailed_group)
        
        # Left Group 2: Standard Resolutions
        standard_group = QGroupBox("Standard resolutions (active base block)")
        standard_layout = QHBoxLayout(standard_group)
        self.standard_list = QListWidget()
        self.standard_list.itemDoubleClicked.connect(self.edit_standard_res)
        standard_layout.addWidget(self.standard_list)
        
        std_btn_layout = QVBoxLayout()
        self.std_add_btn = QPushButton("Add...")
        self.std_add_btn.clicked.connect(self.add_standard_res)
        self.std_edit_btn = QPushButton("Edit...")
        self.std_edit_btn.clicked.connect(self.edit_standard_res)
        self.std_delete_btn = QPushButton("Delete")
        self.std_delete_btn.clicked.connect(self.delete_standard_res)
        
        std_btn_layout.addWidget(self.std_add_btn)
        std_btn_layout.addWidget(self.std_edit_btn)
        std_btn_layout.addWidget(self.std_delete_btn)
        std_btn_layout.addStretch()
        standard_layout.addLayout(std_btn_layout)
        
        left_layout.addWidget(standard_group)
        columns_layout.addLayout(left_layout, 1)
        
        # RIGHT COLUMN
        right_layout = QVBoxLayout()
        
        # Right Group 1: Established Resolutions (Checkbox Grid)
        est_group = QGroupBox("Established resolutions (common resolutions)")
        est_layout = QGridLayout(est_group)
        
        # Define 17 established resolutions checkboxes
        self.est_checkboxes = {}
        est_resolutions = [
            ("720x400 @ 70Hz", 0, 7),
            ("720x400 @ 88Hz", 0, 6),
            ("640x480 @ 60Hz", 0, 5),
            ("640x480 @ 67Hz", 0, 4),
            ("640x480 @ 72Hz", 0, 3),
            ("640x480 @ 75Hz", 0, 2),
            ("800x600 @ 56Hz", 0, 1),
            ("800x600 @ 60Hz", 0, 0),
            
            ("800x600 @ 72Hz", 1, 7),
            ("800x600 @ 75Hz", 1, 6),
            ("832x624 @ 75Hz", 1, 5),
            ("1024x768 @ 87Hz (i)", 1, 4),
            ("1024x768 @ 60Hz", 1, 3),
            ("1024x768 @ 70Hz", 1, 2),
            ("1024x768 @ 75Hz", 1, 1),
            ("1280x1024 @ 75Hz", 1, 0),
            
            ("1152x870 @ 75Hz", 2, 7)
        ]
        
        grid_row = 0
        grid_col = 0
        for label, byte_idx, bit_idx in est_resolutions:
            cb = QCheckBox(label)
            cb.stateChanged.connect(self.on_established_changed)
            est_layout.addWidget(cb, grid_row, grid_col)
            self.est_checkboxes[(byte_idx, bit_idx)] = cb
            
            grid_col += 1
            if grid_col > 1:
                grid_col = 0
                grid_row += 1
                
        right_layout.addWidget(est_group)
        
        # Right Group 2: Extension Blocks
        ext_group = QGroupBox("Extension blocks")
        ext_layout = QHBoxLayout(ext_group)
        self.ext_list = QListWidget()
        self.ext_list.itemDoubleClicked.connect(self.edit_extension_block)
        ext_layout.addWidget(self.ext_list)
        
        ext_btn_layout = QVBoxLayout()
        self.ext_add_btn = QPushButton("Add...")
        self.ext_add_btn.clicked.connect(self.add_extension_block)
        self.ext_edit_btn = QPushButton("Edit...")
        self.ext_edit_btn.clicked.connect(self.edit_extension_block)
        self.ext_delete_btn = QPushButton("Delete")
        self.ext_delete_btn.clicked.connect(self.delete_extension_block)
        
        self.remove_exts_btn = QPushButton("Strip Extension Blocks (TV Fix)")
        self.remove_exts_btn.setStyleSheet("background-color: #721c24; color: #f8d7da; font-weight: bold;")
        self.remove_exts_btn.clicked.connect(self.strip_extension_blocks)
        
        ext_btn_layout.addWidget(self.ext_add_btn)
        ext_btn_layout.addWidget(self.ext_edit_btn)
        ext_btn_layout.addWidget(self.ext_delete_btn)
        ext_btn_layout.addWidget(self.remove_exts_btn)
        ext_btn_layout.addStretch()
        ext_layout.addLayout(ext_btn_layout)
        
        right_layout.addWidget(ext_group)
        
        columns_layout.addLayout(right_layout, 1)
        main_layout.addLayout(columns_layout)
        
        # 3. Footer
        footer_layout = QHBoxLayout()
        
        # System-wide activation action
        self.apply_sys_btn = QPushButton("Apply System-wide (KMS Override)...")
        self.apply_sys_btn.setStyleSheet("background-color: #2b5c8f; color: white; padding: 8px; font-weight: bold;")
        self.apply_sys_btn.clicked.connect(self.apply_system_wide)
        footer_layout.addWidget(self.apply_sys_btn)
        
        footer_layout.addStretch()
        
        exit_btn = QPushButton("Exit")
        exit_btn.clicked.connect(self.close)
        footer_layout.addWidget(exit_btn)
        
        main_layout.addLayout(footer_layout)

    def apply_dark_theme(self):
        """Applies a gorgeous, premium modern dark theme style to Qt."""
        dark_stylesheet = """
        QMainWindow {
            background-color: #121212;
            color: #e0e0e0;
        }
        QWidget {
            background-color: #121212;
            color: #e0e0e0;
            font-family: 'Inter', 'Roboto', sans-serif;
            font-size: 13px;
        }
        QLabel {
            background-color: transparent;
            color: #dcdcdc;
        }
        QGroupBox {
            border: 1px solid #333333;
            border-radius: 6px;
            margin-top: 12px;
            font-weight: bold;
            color: #52a3ff;
            background-color: #1a1a1a;
            padding-top: 15px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 10px;
            padding: 0 3px;
        }
        QComboBox {
            background-color: #252526;
            border: 1px solid #3d3d3d;
            border-radius: 4px;
            padding: 5px;
            color: #ffffff;
        }
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 15px;
            border-left-width: 0px;
        }
        QListWidget {
            background-color: #1e1e1e;
            border: 1px solid #333333;
            border-radius: 4px;
            color: #dcdcdc;
            padding: 5px;
        }
        QListWidget::item:hover {
            background-color: #2d2d2d;
            color: #ffffff;
        }
        QListWidget::item:selected {
            background-color: #0e639c;
            color: #ffffff;
        }
        QPushButton {
            background-color: #2d2d2d;
            border: 1px solid #454545;
            border-radius: 4px;
            padding: 6px 12px;
            color: #dcdcdc;
        }
        QPushButton:hover {
            background-color: #3e3e3e;
            border-color: #52a3ff;
            color: #ffffff;
        }
        QPushButton:pressed {
            background-color: #1a1a1a;
        }
        QCheckBox {
            color: #dcdcdc;
            spacing: 5px;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
            background-color: #252526;
            border: 1px solid #3d3d3d;
            border-radius: 3px;
        }
        QCheckBox::indicator:checked {
            background-color: #0e639c;
            border-color: #52a3ff;
        }
        """
        self.setStyleSheet(dark_stylesheet)

    def refresh_monitors(self):
        self.monitors = system_utils.detect_monitors()
        self.monitor_combo.blockSignals(True)
        self.monitor_combo.clear()
        
        for idx, mon in enumerate(self.monitors):
            label = f"{mon['connector']}"
            if mon['connected']:
                label += " (Connected)"
            else:
                label += " (Disconnected)"
            self.monitor_combo.addItem(label, idx)
            
        self.monitor_combo.blockSignals(False)
        if self.monitors:
            self.monitor_combo.setCurrentIndex(0)
            self.load_monitor(0)

    def load_monitor(self, idx):
        self.current_monitor = self.monitors[idx]
        raw_edid = self.current_monitor['edid_bytes']
        
        if len(raw_edid) > 0:
            try:
                self.edid = EDID(raw_edid)
                self.monitor_info_label.setText(
                    f"Active Override Detected: {self.edid.get_monitor_name()} "
                    f"({self.edid.width_cm}x{self.edid.height_cm} cm) - EDID {self.edid.version}.{self.edid.revision}"
                )
            except Exception as e:
                self.edid = EDID() # load empty default
                self.monitor_info_label.setText(f"Error parsing EDID, loading defaults: {str(e)}")
        else:
            self.edid = EDID()
            self.monitor_info_label.setText("No EDID detected on connector. Loaded LCRU defaults.")
            
        self.load_edid_to_ui()

    def on_monitor_changed(self, idx):
        if idx >= 0:
            self.load_monitor(idx)

    def load_edid_to_ui(self):
        if not self.edid:
            return
            
        # Clear lists
        self.detailed_list.clear()
        self.standard_list.clear()
        self.ext_list.clear()
        
        # 1. Load Detailed Resolutions
        # Keep track of list index map to the descriptors
        for idx, desc in enumerate(self.edid.descriptors):
            if isinstance(desc, DetailedTiming):
                item = QListWidgetItem(str(desc))
                item.setData(Qt.ItemDataRole.UserRole, ('dtd', idx))
                self.detailed_list.addItem(item)
            elif isinstance(desc, DisplayDescriptor):
                # E.g. Monitor Name, Range Limits, Serial
                label = f"[{desc.get_text() or 'Descriptor'}]"
                if desc.tag_type == 0xFC:
                    label = f"Monitor Name: {desc.get_text()}"
                elif desc.tag_type == 0xFF:
                    label = f"Serial Number: {desc.get_text()}"
                elif desc.tag_type == 0xFD:
                    label = "Monitor Range Limits"
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, ('desc', idx))
                self.detailed_list.addItem(item)
                
        # 2. Load Standard Resolutions
        for idx, st in enumerate(self.edid.standard_timings):
            label = f"{st['width']}x{st['refresh_rate']}Hz ({st['aspect_ratio']})"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, idx)
            self.standard_list.addItem(item)
            
        # 3. Load Established Resolutions
        # Set states on established checkboxes
        for (byte_idx, bit_idx), cb in self.est_checkboxes.items():
            cb.blockSignals(True)
            byte_val = self.edid.established_timings[byte_idx]
            is_set = bool(byte_val & (1 << bit_idx))
            cb.setChecked(is_set)
            cb.blockSignals(False)
            
        # 4. Load Extensions
        for idx, ext in enumerate(self.edid.extensions):
            if isinstance(ext, CTAExtension):
                label = f"CTA-861-G Extension ({len(ext.dtds)} DTDs, Audio:{'Yes' if ext.audio else 'No'})"
            else:
                label = f"Raw Extension Block (Tag 0x{ext[0]:02X})"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, idx)
            self.ext_list.addItem(item)

    # Detailed Resolutions Actions
    def add_detailed_res(self):
        # We can add Detailed timings by replacing standard DisplayDescriptors
        # Check if we have slots in base block descriptors (exactly 4 descriptors max)
        detailed_count = sum(1 for d in self.edid.descriptors if isinstance(d, DetailedTiming))
        if detailed_count >= 4:
            QMessageBox.warning(
                self, "Slots Full", 
                "The base block is full (maximum 4 Detailed Timing Descriptors).\n"
                "Please add custom resolutions inside an Extension Block (CTA-861) instead."
            )
            return
            
        dialog = TimingDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_dtd = dialog.get_result()
            
            # Replace the first DisplayDescriptor that is NOT monitor name (FC)
            replaced = False
            for idx, desc in enumerate(self.edid.descriptors):
                if isinstance(desc, DisplayDescriptor) and desc.tag_type != 0xFC:
                    self.edid.descriptors[idx] = new_dtd
                    replaced = True
                    break
            if not replaced:
                # Fallback replacement
                for idx, desc in enumerate(self.edid.descriptors):
                    if isinstance(desc, DisplayDescriptor):
                        self.edid.descriptors[idx] = new_dtd
                        break
                        
            self.load_edid_to_ui()

    def edit_detailed_res(self):
        item = self.detailed_list.currentItem()
        if not item:
            QMessageBox.information(self, "Edit Detailed Timing", "Select a detailed timing to edit.")
            return
            
        role_type, idx = item.data(Qt.ItemDataRole.UserRole)
        if role_type == 'dtd':
            dtd = self.edid.descriptors[idx]
            dialog = TimingDialog(self, dtd)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.edid.descriptors[idx] = dialog.get_result()
                self.load_edid_to_ui()
        else:
            # Replaces display descriptor with a new Detailed Timing
            desc = self.edid.descriptors[idx]
            if desc.tag_type == 0xFC:
                # Rename monitor
                name, ok = QFileDialog.getSaveFileName(self, "Rename Monitor") # wait, custom input box is better
                from PySide6.QtWidgets import QInputDialog
                name, ok = QInputDialog.getText(self, "Rename Monitor", "Monitor Name:", text=desc.get_text())
                if ok and name:
                    desc.set_text(name)
                    self.load_edid_to_ui()
            else:
                reply = QMessageBox.question(
                    self, "Convert Descriptor", 
                    "Do you want to convert this textual descriptor into a Detailed Timing resolution?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
                    dialog = TimingDialog(self)
                    if dialog.exec() == QDialog.DialogCode.Accepted:
                        self.edid.descriptors[idx] = dialog.get_result()
                        self.load_edid_to_ui()

    def delete_detailed_res(self):
        item = self.detailed_list.currentItem()
        if not item:
            return
        role_type, idx = item.data(Qt.ItemDataRole.UserRole)
        if role_type == 'dtd':
            # Detailed timing descriptor can't just be deleted because base EDID expects exactly 4 descriptor blocks.
            # We convert it back into an empty / text DisplayDescriptor (unspecified text 0xFE)
            self.edid.descriptors[idx] = DisplayDescriptor(0xFE, b"LCRU Blank")
            self.load_edid_to_ui()
        else:
            QMessageBox.information(
                self, "Cannot Delete", 
                "You cannot delete a textual descriptor slot because standard base EDID "
                "requires exactly 4 descriptor blocks. You can edit it or replace it instead."
            )

    # Standard Resolutions Actions
    def add_standard_res(self):
        if len(self.edid.standard_timings) >= 8:
            QMessageBox.warning(self, "Full", "The base EDID block allows at most 8 Standard Timing slots.")
            return
            
        dialog = StandardResDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.edid.standard_timings.append(dialog.get_result())
            self.load_edid_to_ui()

    def edit_standard_res(self):
        item = self.standard_list.currentItem()
        if not item:
            return
        idx = item.data(Qt.ItemDataRole.UserRole)
        st = self.edid.standard_timings[idx]
        
        dialog = StandardResDialog(self, st['width'], st['aspect_ratio'], st['refresh_rate'])
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.edid.standard_timings[idx] = dialog.get_result()
            self.load_edid_to_ui()

    def delete_standard_res(self):
        item = self.standard_list.currentItem()
        if not item:
            return
        idx = item.data(Qt.ItemDataRole.UserRole)
        del self.edid.standard_timings[idx]
        self.load_edid_to_ui()

    # Established Resolutions Actions
    def on_established_changed(self):
        # Update established timings bytearray
        for (byte_idx, bit_idx), cb in self.est_checkboxes.items():
            if cb.isChecked():
                self.edid.established_timings[byte_idx] |= (1 << bit_idx)
            else:
                self.edid.established_timings[byte_idx] &= ~(1 << bit_idx)

    # Extension Block Actions
    def add_extension_block(self):
        if len(self.edid.extensions) >= 4:
            QMessageBox.warning(self, "Full", "LCRU supports at most 4 Extension Blocks.")
            return
            
        dialog = ExtensionDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.edid.extensions.append(dialog.get_result())
            self.load_edid_to_ui()

    def edit_extension_block(self):
        item = self.ext_list.currentItem()
        if not item:
            return
        idx = item.data(Qt.ItemDataRole.UserRole)
        ext = self.edid.extensions[idx]
        
        if isinstance(ext, CTAExtension):
            dialog = ExtensionDialog(self, ext)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.edid.extensions[idx] = dialog.get_result()
                self.load_edid_to_ui()
        else:
            QMessageBox.information(self, "Raw Block", "This is a raw/unsupported extension block, cannot edit graphically.")

    def delete_extension_block(self):
        item = self.ext_list.currentItem()
        if not item:
            return
        idx = item.data(Qt.ItemDataRole.UserRole)
        del self.edid.extensions[idx]
        self.load_edid_to_ui()

    def strip_extension_blocks(self):
        """TV Troll Mode: clear all extensions blocks so it identifies strictly as a basic DVI/PC Monitor."""
        reply = QMessageBox.question(
            self, "Strip Extension Blocks", 
            "This will REMOVE all extension blocks (CTA-861, audio capability, HDMI features, HDR metadata, etc.).\n\n"
            "This is highly effective for forcing HDMI TVs to treat the signal as a standard PC monitor (disabling audio / TV processing issues).\n\n"
            "Do you want to proceed?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.edid.remove_extension_blocks()
            self.load_edid_to_ui()
            QMessageBox.information(
                self, "Extensions Stripped", 
                "Extension blocks have been removed. Click 'Apply System-wide' to configure the monitor."
            )

    # Global Actions
    def import_edid(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import EDID Binary", "", "EDID Files (*.bin *.edid *.dat);;All Files (*)"
        )
        if file_path:
            try:
                with open(file_path, "rb") as f:
                    data = f.read()
                self.edid = EDID(data)
                self.load_edid_to_ui()
                self.monitor_info_label.setText(f"Imported EDID: {self.edid.get_monitor_name()} (from file)")
            except Exception as e:
                QMessageBox.critical(self, "Import Error", f"Failed to parse EDID file:\n{str(e)}")

    def export_edid(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export EDID Binary", "custom_override.bin", "EDID Files (*.bin *.edid *.dat);;All Files (*)"
        )
        if file_path:
            try:
                data = self.edid.compile()
                with open(file_path, "wb") as f:
                    f.write(data)
                QMessageBox.information(self, "Export Success", f"EDID compiled and saved to:\n{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", f"Failed to compile and write EDID:\n{str(e)}")

    def reset_edid(self):
        reply = QMessageBox.question(
            self, "Reset EDID", "Revert all settings for this monitor back to default?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            # reload from original connection bytes
            raw_edid = self.current_monitor['edid_bytes']
            if len(raw_edid) > 0:
                self.edid = EDID(raw_edid)
            else:
                self.edid = EDID()
            self.load_edid_to_ui()

    def apply_system_wide(self):
        connector = self.current_monitor['connector']
        try:
            edid_bytes = self.edid.compile()
            wizard = ApplyWizard(self, connector, edid_bytes)
            wizard.exec()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to generate configurations:\n{str(e)}")
