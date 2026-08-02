import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Linux Custom Resolution Utility")
    app.setApplicationDisplayName("LCRU")
    app.setApplicationVersion("2.0.0")
    app.setOrganizationName("Spicywonda")
    app.setStyle("Fusion")
    icon_candidates = (
        Path(__file__).resolve().parent / "assets" / "lcru.svg",
        Path(sys.prefix) / "share" / "icons" / "hicolor" / "scalable" / "apps" / "lcru.svg",
    )
    for icon_path in icon_candidates:
        if icon_path.exists():
            app.setWindowIcon(QIcon(str(icon_path)))
            break

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
