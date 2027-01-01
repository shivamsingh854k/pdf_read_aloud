import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QLabel,
)


class PDFReader(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("PDF Reader")
        self.resize(1200, 800)

        label = QLabel("Welcome to PDF Reader")
        label.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
        """)
        label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.setCentralWidget(label)


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = PDFReader()
    window.show()

    sys.exit(app.exec())