from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, 
                             QLabel, QCheckBox, QPushButton, 
                             QGroupBox, QListWidget, QListWidgetItem, QMessageBox)
from ui.timing_dialog import TimingDialog
from edid_parser import CTAExtension, DetailedTiming

class ExtensionDialog(QDialog):
    def __init__(self, parent=None, cta=None):
        super().__init__(parent)
        self.setWindowTitle("Extension Block - CTA-861")
        self.resize(500, 450)
        
        self.cta = cta if cta is not None else CTAExtension(
            revision=3, dtds=[], data_blocks=[],
            underscan=False, audio=True, ycbcr444=True, ycbcr422=True
        )
        
        self.init_ui()
        self.load_cta_data()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        
        # General capabilities group
        caps_group = QGroupBox("Capabilities")
        caps_layout = QVBoxLayout(caps_group)
        
        self.audio_check = QCheckBox("Basic audio supported (HDMI Audio)")
        self.ycbcr444_check = QCheckBox("YCbCr 4:4:4 supported")
        self.ycbcr422_check = QCheckBox("YCbCr 4:2:2 supported")
        self.underscan_check = QCheckBox("Underscan supported")
        
        caps_layout.addWidget(self.audio_check)
        caps_layout.addWidget(self.ycbcr444_check)
        caps_layout.addWidget(self.ycbcr422_check)
        caps_layout.addWidget(self.underscan_check)
        
        main_layout.addWidget(caps_group)
        
        # Detailed Resolutions list group
        res_group = QGroupBox("Detailed resolutions (in extension block)")
        res_layout = QHBoxLayout(res_group)
        
        self.res_list = QListWidget()
        self.res_list.itemDoubleClicked.connect(self.edit_resolution)
        res_layout.addWidget(self.res_list)
        
        # Buttons column
        btn_layout = QVBoxLayout()
        self.add_btn = QPushButton("Add...")
        self.add_btn.clicked.connect(self.add_resolution)
        self.edit_btn = QPushButton("Edit...")
        self.edit_btn.clicked.connect(self.edit_resolution)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.clicked.connect(self.delete_resolution)
        
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.edit_btn)
        btn_layout.addWidget(self.delete_btn)
        btn_layout.addStretch()
        
        res_layout.addLayout(btn_layout)
        main_layout.addWidget(res_group)
        
        # Ok/Cancel buttons
        bottom_layout = QHBoxLayout()
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        
        bottom_layout.addStretch()
        bottom_layout.addWidget(ok_btn)
        bottom_layout.addWidget(cancel_btn)
        main_layout.addLayout(bottom_layout)

    def load_cta_data(self):
        self.audio_check.setChecked(self.cta.audio)
        self.ycbcr444_check.setChecked(self.cta.ycbcr444)
        self.ycbcr422_check.setChecked(self.cta.ycbcr422)
        self.underscan_check.setChecked(self.cta.underscan)
        
        # Populate resolutions
        self.refresh_list()

    def refresh_list(self):
        self.res_list.clear()
        for idx, dtd in enumerate(self.cta.dtds):
            item = QListWidgetItem(str(dtd))
            item.setData(Qt.ItemDataRole.UserRole, idx)
            self.res_list.addItem(item)

    def add_resolution(self):
        dialog = TimingDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_dtd = dialog.get_result()
            self.cta.dtds.append(new_dtd)
            self.refresh_list()

    def edit_resolution(self):
        selected_item = self.res_list.currentItem()
        if not selected_item:
            QMessageBox.information(self, "Edit Resolution", "Please select a resolution to edit.")
            return
            
        idx = selected_item.data(Qt.ItemDataRole.UserRole)
        dtd = self.cta.dtds[idx]
        
        dialog = TimingDialog(self, dtd)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.cta.dtds[idx] = dialog.get_result()
            self.refresh_list()

    def delete_resolution(self):
        selected_item = self.res_list.currentItem()
        if not selected_item:
            QMessageBox.information(self, "Delete Resolution", "Please select a resolution to delete.")
            return
            
        idx = selected_item.data(Qt.ItemDataRole.UserRole)
        del self.cta.dtds[idx]
        self.refresh_list()

    def get_result(self):
        # Update self.cta flags before returning
        self.cta.audio = self.audio_check.isChecked()
        self.cta.ycbcr444 = self.ycbcr444_check.isChecked()
        self.cta.ycbcr422 = self.ycbcr422_check.isChecked()
        self.cta.underscan = self.underscan_check.isChecked()
        return self.cta
