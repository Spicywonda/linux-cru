from __future__ import annotations

import os
import platform
import shutil
import tempfile

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from system_utils import (
    detect_initramfs_tool,
    generate_apply_script,
    get_boot_parameter,
)


class ApplyWizard(QDialog):
    def __init__(
        self,
        parent=None,
        connector: str = "HDMI-A-1",
        edid_bytes: bytes = b"",
        card: str = "",
    ):
        super().__init__(parent)
        self.setWindowTitle("Install EDID override")
        self.setMinimumSize(720, 620)
        self.connector = connector
        self.card = card
        self.edid_bytes = edid_bytes
        self.filename = f"lcru_{connector}_{card}.bin" if card else f"lcru_{connector}.bin"
        self.boot_parameter = get_boot_parameter(connector, self.filename)
        self.script_content = generate_apply_script(connector, edid_bytes, card)
        self.temp_path: str | None = None
        self.process: QProcess | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        title = QLabel("Install this override at early boot")
        title.setObjectName("pageTitle")
        layout.addWidget(title)
        distro, builder = detect_initramfs_tool()
        environment = QLabel(f"{distro} · {builder}")
        environment.setObjectName("statusPill")
        layout.addWidget(environment, alignment=Qt.AlignmentFlag.AlignLeft)

        explanation = QLabel(
            "LCRU installs the EDID under /usr/lib/firmware/edid and adds it to the "
            "active initramfs builder. Existing configuration is kept in a dedicated "
            "LCRU hook or drop-in. The installer also configures supported GRUB and systemd-boot entries."
        )
        explanation.setWordWrap(True)
        explanation.setObjectName("dialogHint")
        layout.addWidget(explanation)

        tabs = QTabWidget()
        layout.addWidget(tabs, 1)

        automatic = QWidget()
        auto_layout = QVBoxLayout(automatic)
        auto_title = QLabel("Automatic installation")
        auto_title.setObjectName("sectionTitle")
        auto_layout.addWidget(auto_title)
        auto_text = QLabel(
            "Uses Polkit to request administrator access, validates the EDID, creates a "
            "recoverable backup when appropriate, and rebuilds all installed initramfs images."
        )
        auto_text.setWordWrap(True)
        auto_layout.addWidget(auto_text)
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Installer output will appear here…")
        self.output.setObjectName("console")
        auto_layout.addWidget(self.output, 1)
        self.apply_btn = QPushButton("Install with administrator access")
        self.apply_btn.setObjectName("primaryButton")
        self.apply_btn.clicked.connect(self.run_apply_automatically)
        auto_layout.addWidget(self.apply_btn)
        if platform.system() != "Linux" or shutil.which("pkexec") is None:
            self.apply_btn.setEnabled(False)
            self.apply_btn.setToolTip("Automatic installation is available on Linux with pkexec.")
            preview_note = QLabel(
                "Automatic apply is disabled on this computer. Export the script now "
                "and run it on the target Linux machine."
            )
            preview_note.setObjectName("warningCard")
            preview_note.setWordWrap(True)
            auto_layout.insertWidget(2, preview_note)
        tabs.addTab(automatic, "Automatic")

        export_tab = QWidget()
        export_layout = QVBoxLayout(export_tab)
        export_title = QLabel("Portable installer script")
        export_title.setObjectName("sectionTitle")
        export_layout.addWidget(export_title)
        export_description = QLabel(
            "Save a standalone shell script containing this EDID. It supports mkinitcpio, "
            "initramfs-tools, dracut, and booster, and can be audited before running it."
        )
        export_description.setWordWrap(True)
        export_layout.addWidget(export_description)
        export_layout.addStretch()
        save_button = QPushButton("Save portable installer…")
        save_button.clicked.connect(self.save_installer_script)
        export_layout.addWidget(save_button)
        tabs.addTab(export_tab, "Export script")

        preview_tab = QWidget()
        preview_layout = QVBoxLayout(preview_tab)
        preview = QTextEdit()
        preview.setReadOnly(True)
        preview.setPlainText(self.script_content)
        preview.setObjectName("console")
        preview_layout.addWidget(preview)
        tabs.addTab(preview_tab, "Review script")
        if not self.apply_btn.isEnabled():
            tabs.setCurrentWidget(export_tab)

        parameter_box = QGroupBox("Required boot parameter")
        parameter_layout = QVBoxLayout(parameter_box)
        parameter = QLabel(self.boot_parameter)
        parameter.setObjectName("codeValue")
        parameter.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        parameter.setWordWrap(True)
        parameter_layout.addWidget(parameter)
        warning = QLabel(
            "Keep a known-good boot entry available. An unsupported timing can produce "
            "a blank screen until the override is removed."
        )
        warning.setObjectName("dialogHint")
        warning.setWordWrap(True)
        parameter_layout.addWidget(warning)
        layout.addWidget(parameter_box)

        bottom = QHBoxLayout()
        bottom.addStretch()
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        bottom.addWidget(close)
        layout.addLayout(bottom)

    def save_installer_script(self) -> None:
        suggested = os.path.join(os.path.expanduser("~"), f"install_lcru_{self.connector}.sh")
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save portable LCRU installer", suggested, "Shell scripts (*.sh)"
        )
        if not file_path:
            return
        try:
            with open(file_path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(self.script_content)
            os.chmod(file_path, 0o755)
        except OSError as error:
            QMessageBox.critical(self, "Could not save installer", str(error))
            return
        QMessageBox.information(
            self,
            "Installer saved",
            f"Saved to:\n{file_path}\n\nRun it on Linux with:\nsudo {file_path}",
        )

    def run_apply_automatically(self) -> None:
        if self.process is not None:
            return
        descriptor, self.temp_path = tempfile.mkstemp(prefix="lcru-", suffix=".sh")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(self.script_content)
            os.chmod(self.temp_path, 0o700)
        except OSError as error:
            self._cleanup_temp()
            QMessageBox.critical(self, "Could not prepare installer", str(error))
            return

        self.output.clear()
        self.output.append("Waiting for administrator authentication…")
        self.apply_btn.setEnabled(False)
        self.apply_btn.setText("Installing…")
        self.process = QProcess(self)
        self.process.setProgram("pkexec")
        self.process.setArguments(["/bin/sh", self.temp_path])
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self._read_process_output)
        self.process.finished.connect(self._process_finished)
        self.process.errorOccurred.connect(self._process_error)
        self.process.start()

    def _read_process_output(self) -> None:
        if self.process is None:
            return
        text = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if text:
            self.output.moveCursor(QTextCursor.MoveOperation.End)
            self.output.insertPlainText(text)

    def _process_finished(self, exit_code: int, _status) -> None:
        self._read_process_output()
        success = exit_code == 0 and _status == QProcess.ExitStatus.NormalExit
        self._cleanup_process()
        if success:
            QMessageBox.information(
                self,
                "Override installed",
                "The EDID was installed and the initramfs was rebuilt successfully. "
                "The boot entry is configured. Reboot when ready.",
            )
        elif (exit_code == 3 and _status == QProcess.ExitStatus.NormalExit
              and "[LCRU] Manual boot configuration required." in self.output.toPlainText()):
            QMessageBox.information(self, "Boot configuration needed",
                                    "Firmware is ready. Add the displayed parameter to your boot entry before rebooting.")
        else:
            QMessageBox.critical(
                self,
                "Installation did not complete",
                f"The installer exited with code {exit_code}. Review the complete output "
                "in this window; no success was assumed.",
            )

    def _process_error(self, _error) -> None:
        if self.process is None:
            return
        message = self.process.errorString()
        self.output.append(f"\nCould not start installer: {message}")
        self._cleanup_process()
        QMessageBox.critical(self, "Could not start installer", message)

    def _cleanup_temp(self) -> None:
        if self.temp_path and os.path.exists(self.temp_path):
            try:
                os.remove(self.temp_path)
            except OSError:
                pass
        self.temp_path = None

    def _cleanup_process(self) -> None:
        if self.process is not None:
            self.process.deleteLater()
        self.process = None
        self._cleanup_temp()
        self.apply_btn.setEnabled(
            platform.system() == "Linux" and shutil.which("pkexec") is not None
        )
        self.apply_btn.setText("Install with administrator access")

    def reject(self) -> None:
        if self.process is None:
            super().reject()

    def closeEvent(self, event) -> None:
        if self.process is not None and self.process.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.warning(
                self,
                "Installation is running",
                "Wait for the initramfs rebuild to finish before closing this window.",
            )
            event.ignore()
            return
        self._cleanup_temp()
        super().closeEvent(event)
