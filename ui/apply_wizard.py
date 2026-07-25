import os
import tempfile
import subprocess
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, 
                             QLabel, QPushButton, QTextEdit, 
                             QFileDialog, QMessageBox, QTabWidget, QWidget, QGroupBox)
from PySide6.QtCore import Qt
from system_utils import generate_apply_script

class ApplyWizard(QDialog):
    def __init__(self, parent=None, connector="HDMI-A-1", edid_bytes=b""):
        super().__init__(parent)
        self.setWindowTitle("System Configuration Wizard")
        self.resize(600, 480)
        
        self.connector = connector
        self.edid_bytes = edid_bytes
        
        self.script_content = generate_apply_script(self.connector, self.edid_bytes)
        
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        
        title_label = QLabel("Apply Custom EDID System-wide")
        title_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #52a3ff;")
        main_layout.addWidget(title_label)
        
        desc_label = QLabel(
            f"To force the custom EDID on <b>{self.connector}</b>, Linux requires the modified EDID "
            "binary to be loaded by the kernel at boot. This is done via <b>KMS (Kernel Mode Setting)</b> "
            "and requires copying the file, updating your initramfs configuration, and adding kernel command line options."
        )
        desc_label.setWordWrap(True)
        main_layout.addWidget(desc_label)
        
        # Tabs for options
        self.tabs = QTabWidget()
        
        # Tab 1: Automated Apply
        auto_widget = QWidget()
        auto_layout = QVBoxLayout(auto_widget)
        
        auto_desc = QLabel(
            "<b>Option 1: Apply Automatically (Polkit / pkexec)</b><br><br>"
            "This will run the LCRU system configuration script directly. The system will prompt you for "
            "your administrator password to write files to <i>/usr/lib/firmware/edid/</i>, "
            "update <i>/etc/mkinitcpio.conf</i>, and run <i>mkinitcpio -P</i>."
        )
        auto_desc.setWordWrap(True)
        auto_layout.addWidget(auto_desc)
        auto_layout.addStretch()
        
        self.apply_btn = QPushButton("Apply System-wide Instantly")
        self.apply_btn.setStyleSheet("background-color: #1e3d59; color: white; padding: 10px; font-weight: bold;")
        self.apply_btn.clicked.connect(self.run_apply_automatically)
        auto_layout.addWidget(self.apply_btn)
        
        self.tabs.addTab(auto_widget, "Automatic Apply")
        
        # Tab 2: Export script
        script_widget = QWidget()
        script_layout = QVBoxLayout(script_widget)
        
        script_desc = QLabel(
            "<b>Option 2: Save Installer Script</b><br><br>"
            "Generate a custom standalone bash installer script containing your EDID. "
            "You can save it, inspect it in a text editor to verify what files are written, "
            "and run it manually using:<br>"
            "<font color='#55ff55'><b>chmod +x apply_edid.sh && sudo ./apply_edid.sh</b></font>"
        )
        script_desc.setWordWrap(True)
        script_layout.addWidget(script_desc)
        script_layout.addStretch()
        
        self.save_script_btn = QPushButton("Generate and Save Installer Script (.sh)...")
        self.save_script_btn.clicked.connect(self.save_installer_script)
        script_layout.addWidget(self.save_script_btn)
        
        self.tabs.addTab(script_widget, "Save Script")
        
        # Tab 3: Manual instructions / script text
        manual_widget = QWidget()
        manual_layout = QVBoxLayout(manual_widget)
        
        manual_desc = QLabel("<b>Option 3: Manual timings & script preview</b>")
        manual_layout.addWidget(manual_desc)
        
        self.text_preview = QTextEdit()
        self.text_preview.setReadOnly(True)
        self.text_preview.setText(self.script_content)
        self.text_preview.setStyleSheet("font-family: monospace; background-color: #1b1b1b; color: #dcdcdc;")
        manual_layout.addWidget(self.text_preview)
        
        self.tabs.addTab(manual_widget, "Preview Script & Info")
        
        main_layout.addWidget(self.tabs)
        
        # Kernel parameter reminder at bottom
        reminder_box = QGroupBox("CRITICAL: Boot Parameter Required")
        reminder_layout = QVBoxLayout(reminder_box)
        
        param_text = (
            "After applying, you <b>MUST</b> add this boot parameter to your bootloader configuration "
            "(e.g., GRUB, systemd-boot) to load the EDID:<br><br>"
            f"<font color='#ffaa33'><b>drm.edid_firmware={self.connector}:edid/cru_{self.connector}.bin video={self.connector}:e</b></font>"
        )
        reminder_label = QLabel(param_text)
        reminder_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        reminder_label.setWordWrap(True)
        reminder_layout.addWidget(reminder_label)
        main_layout.addWidget(reminder_box)
        
        # Close button
        bottom_layout = QHBoxLayout()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        bottom_layout.addStretch()
        bottom_layout.addWidget(close_btn)
        main_layout.addLayout(bottom_layout)

    def save_installer_script(self):
        home_path = os.path.expanduser("~")
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save LCRU Installer Script", 
            os.path.join(home_path, f"apply_cru_{self.connector}.sh"), 
            "Shell Scripts (*.sh)"
        )
        
        if file_path:
            try:
                with open(file_path, "w") as f:
                    f.write(self.script_content)
                os.chmod(file_path, 0o755)
                QMessageBox.information(
                    self, "Script Saved", 
                    f"Installer script successfully saved to:\n{file_path}\n\n"
                    f"To execute it, run in terminal:\nsudo {file_path}"
                )
            except Exception as e:
                QMessageBox.critical(self, "Save Error", f"Could not save script file:\n{str(e)}")

    def run_apply_automatically(self):
        # We write script to a temp file, then call pkexec to run bash on it
        temp_fd, temp_path = tempfile.mkstemp(suffix=".sh")
        try:
            with os.fdopen(temp_fd, "w") as f:
                f.write(self.script_content)
            os.chmod(temp_path, 0o755)
            
            # Execute using pkexec
            # pkexec runs the script as root, prompting GUI authentication
            cmd = ["pkexec", "/bin/bash", temp_path]
            
            self.apply_btn.setEnabled(False)
            self.apply_btn.setText("Applying changes (waiting for auth)...")
            
            # Use subprocess to run
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            stdout, stderr = process.communicate()
            
            if process.returncode == 0:
                QMessageBox.information(
                    self, "Success", 
                    f"LCRU has successfully applied your custom EDID for {self.connector}!\n\n"
                    "Step 1: The binary has been written to firmware directory.\n"
                    "Step 2: Initramfs has been regenerated.\n\n"
                    "Step 3: IMPORTANT! Ensure you have the boot parameter added to your kernel command line:\n"
                    f"drm.edid_firmware={self.connector}:edid/cru_{self.connector}.bin video={self.connector}:e\n\n"
                    "Please reboot your system to apply modifications."
                )
            else:
                # Check if user cancelled or command failed
                if "pkexec" in stderr or "polkit" in stderr or not stdout:
                    QMessageBox.warning(
                        self, "Authentication Failed or Cancelled", 
                        "The application could not get administrative permissions. "
                        "Please use Option 2 (Save Script) and run it manually in the terminal."
                    )
                else:
                    QMessageBox.critical(
                        self, "Execution Error", 
                        f"The configuration script encountered an error (code {process.returncode}):\n{stderr}\n{stdout}"
                    )
        except Exception as e:
            QMessageBox.critical(self, "System Error", f"Failed to run installer:\n{str(e)}")
        finally:
            # Clean up temp file
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
            self.apply_btn.setEnabled(True)
            self.apply_btn.setText("Apply System-wide Instantly")
