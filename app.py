import sys
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow

def main():
    # Start Qt Application
    app = QApplication(sys.argv)
    app.setApplicationName("Linux Custom Resolution Utility")
    app.setApplicationDisplayName("LCRU")
    
    # Launch main window
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
