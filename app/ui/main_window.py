
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QListWidget,
    QSplitter,
    QFileDialog,
    QFrame,
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView


class PDFReader(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("PDF Reader")
        self.resize(1200, 800)

        # PDF document engine
        self.document = QPdfDocument(self)

        # Main layout
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Toolbar
        toolbar = QHBoxLayout()

        self.open_button = QPushButton("Open PDF")
        self.open_button.clicked.connect(self.open_pdf)

        self.zoom_out_button = QPushButton("−")
        self.zoom_out_button.clicked.connect(self.zoom_out)

        self.zoom_in_button = QPushButton("+")
        self.zoom_in_button.clicked.connect(self.zoom_in)

        self.fit_button = QPushButton("Fit Page")
        self.fit_button.clicked.connect(self.fit_page)

        self.page_label = QLabel("No document open")

        toolbar.addWidget(self.open_button)
        toolbar.addWidget(self.zoom_out_button)
        toolbar.addWidget(self.zoom_in_button)
        toolbar.addWidget(self.fit_button)
        toolbar.addStretch()
        toolbar.addWidget(self.page_label)

        main_layout.addLayout(toolbar)

        # Main content splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left sidebar
        sidebar = QFrame()
        sidebar.setMinimumWidth(180)
        sidebar.setMaximumWidth(260)

        sidebar_layout = QVBoxLayout(sidebar)

        sidebar_title = QLabel("Library")
        sidebar_title.setStyleSheet(
            "font-size: 20px; font-weight: bold;"
        )

        self.sidebar_list = QListWidget()
        self.sidebar_list.addItems([
            "Recent Documents",
            "Bookmarks",
            "Reading History",
        ])

        sidebar_layout.addWidget(sidebar_title)
        sidebar_layout.addWidget(self.sidebar_list)

        # PDF viewer
        self.pdf_view = QPdfView()
        self.pdf_view.setDocument(self.document)
        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.FitInView
        )

        splitter.addWidget(sidebar)
        splitter.addWidget(self.pdf_view)
        splitter.setSizes([220, 980])

        main_layout.addWidget(splitter)

        # Read Aloud panel
        player = QFrame()
        player_layout = QHBoxLayout(player)

        player_title = QLabel("Read Aloud")
        self.play_button = QPushButton("▶ Play")
        self.stop_button = QPushButton("■ Stop")

        self.play_button.setEnabled(False)
        self.stop_button.setEnabled(False)

        player_layout.addWidget(player_title)
        player_layout.addStretch()
        player_layout.addWidget(self.play_button)
        player_layout.addWidget(self.stop_button)

        main_layout.addWidget(player)

        self.statusBar().showMessage("Ready")

    def open_pdf(self):

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open PDF Document",
            "",
            "PDF Files (*.pdf)"
        )

        if not path:
            return

        self.document.close()
        self.document.load(path)

        self.page_label.setText(
            f"Pages: {self.document.pageCount()}"
        )

        self.setWindowTitle(
            f"PDF Reader - {path.split('/')[-1]}"
        )

        self.statusBar().showMessage(
            "PDF opened successfully"
        )

    def zoom_in(self):
        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.Custom
        )
        self.pdf_view.setZoomFactor(
            self.pdf_view.zoomFactor() * 1.2
        )

    def zoom_out(self):
        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.Custom
        )
        self.pdf_view.setZoomFactor(
            self.pdf_view.zoomFactor() / 1.2
        )

    def fit_page(self):
        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.FitInView
        )


