
import sys

from PySide6.QtWidgets import QApplication
from app.ui.main_window import PDFReader


app = QApplication(sys.argv)

window = PDFReader()
window.show()

sys.exit(app.exec())
