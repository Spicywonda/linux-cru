import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from edid_parser import CTAExtension
from ui.timing_dialog import TimingDialog


class ExtensionDialog(QDialog):
    def __init__(self, parent=None, cta=None):
        super().__init__(parent)
        self.setWindowTitle("CTA-861 extension")
        self.resize(580, 520)

        # Work on a copy so Cancel really discards additions, edits and deletes.
        self.cta = (
            copy.deepcopy(cta)
            if cta is not None
            else CTAExtension(
                revision=3,
                dtds=[],
                data_blocks=[],
                underscan=False,
                audio=True,
                ycbcr444=True,
                ycbcr422=True,
            )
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

        self.capacity_label = QLabel()
        self.capacity_label.setObjectName("dialogHint")
        main_layout.addWidget(self.capacity_label)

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
        data_size = sum(1 + len(block["payload"]) for block in self.cta.data_blocks)
        capacity = max(0, (127 - (4 + data_size)) // 18)
        remaining = capacity - len(self.cta.dtds)
        self.capacity_label.setText(
            f"CTA capacity: {len(self.cta.dtds)} of {capacity} detailed timings used · "
            f"{max(0, remaining)} available"
        )
        self.add_btn.setEnabled(remaining > 0)

    def add_resolution(self):
        if not self.add_btn.isEnabled():
            QMessageBox.warning(
                self,
                "CTA block is full",
                "Delete a detailed timing or remove a CTA data block before adding another mode.",
            )
            return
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
            QMessageBox.information(
                self, "Delete Resolution", "Please select a resolution to delete."
            )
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
