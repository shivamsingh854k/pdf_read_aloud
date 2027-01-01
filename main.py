
import sys

from PySide6.QtWidgets import QApplication
from app.ui.main_window import PDFReader


if __name__ == "__main__":

    app = QApplication(sys.argv)

    app.setApplicationName("PDF Reader")

    window = PDFReader()
    window.show()

    sys.exit(app.exec())
