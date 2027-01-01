
import os
import pymupdf

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QMainWindow,
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QLineEdit,
    QSpinBox,
    QListWidget,
    QSplitter,
    QMessageBox,
    QFrame,
)

from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView


class PDFReader(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("PDF Reader")
        self.resize(1200, 800)

        self.document = QPdfDocument(self)
        self.pdf_path = None
        self.current_page = 0
        self.search_results = []

        self.document.statusChanged.connect(
            self.on_document_status_changed
        )

        self.create_ui()

    # -------------------------------------------------
    # MAIN USER INTERFACE
    # -------------------------------------------------

    def create_ui(self):

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(5, 5, 5, 5)

        # TOOLBAR
        toolbar = QHBoxLayout()

        self.open_button = QPushButton("Open PDF")
        self.open_button.clicked.connect(self.open_pdf)
        toolbar.addWidget(self.open_button)

        self.previous_button = QPushButton("Previous")
        self.previous_button.clicked.connect(self.previous_page)
        toolbar.addWidget(self.previous_button)

        self.next_button = QPushButton("Next")
        self.next_button.clicked.connect(self.next_page)
        toolbar.addWidget(self.next_button)

        toolbar.addWidget(QLabel("Page:"))

        self.page_input = QSpinBox()
        self.page_input.setMinimum(1)
        self.page_input.setMaximum(1)
        self.page_input.setFixedWidth(65)
        self.page_input.valueChanged.connect(self.go_to_page)
        toolbar.addWidget(self.page_input)

        self.page_count_label = QLabel("/ 0")
        toolbar.addWidget(self.page_count_label)

        toolbar.addSpacing(10)

        self.zoom_out_button = QPushButton("-")
        self.zoom_out_button.clicked.connect(self.zoom_out)
        toolbar.addWidget(self.zoom_out_button)

        self.zoom_in_button = QPushButton("+")
        self.zoom_in_button.clicked.connect(self.zoom_in)
        toolbar.addWidget(self.zoom_in_button)

        self.fit_button = QPushButton("Fit Page")
        self.fit_button.clicked.connect(self.fit_page)
        toolbar.addWidget(self.fit_button)

        toolbar.addSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search in PDF...")
        self.search_input.returnPressed.connect(self.search_pdf)
        toolbar.addWidget(self.search_input)

        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.search_pdf)
        toolbar.addWidget(self.search_button)

        self.copy_button = QPushButton("Copy Page Text")
        self.copy_button.clicked.connect(self.copy_page_text)
        toolbar.addWidget(self.copy_button)

        main_layout.addLayout(toolbar)

        # MAIN CONTENT SPLITTER
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # SIDEBAR
        sidebar = QWidget()
        sidebar_layout = QVBoxLayout(sidebar)

        sidebar_layout.addWidget(QLabel("Recent Documents"))

        self.recent_list = QListWidget()
        sidebar_layout.addWidget(self.recent_list)

        sidebar_layout.addWidget(QLabel("Bookmarks"))

        self.bookmark_list = QListWidget()
        sidebar_layout.addWidget(self.bookmark_list)

        sidebar_layout.addWidget(QLabel("Reading History"))

        self.history_list = QListWidget()
        sidebar_layout.addWidget(self.history_list)

        sidebar.setMinimumWidth(180)
        sidebar.setMaximumWidth(260)

        splitter.addWidget(sidebar)

        # PDF VIEWER
        self.pdf_view = QPdfView()
        self.pdf_view.setDocument(self.document)

        # Display multiple pages in a continuous view.
        self.pdf_view.setPageMode(
            QPdfView.PageMode.MultiPage
        )

        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.FitInView
        )

        self.pdf_view.pageNavigator().currentPageChanged.connect(
            self.update_page_display
        )

        splitter.addWidget(self.pdf_view)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)

        main_layout.addWidget(splitter, 1)

        # READ ALOUD PANEL
        read_aloud_frame = QFrame()
        read_aloud_layout = QHBoxLayout(read_aloud_frame)

        read_aloud_layout.addWidget(QLabel("Read Aloud:"))

        self.play_button = QPushButton("Play")
        self.play_button.setEnabled(False)
        read_aloud_layout.addWidget(self.play_button)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        read_aloud_layout.addWidget(self.stop_button)

        read_aloud_layout.addStretch()

        main_layout.addWidget(read_aloud_frame, 0)

        # STATUS BAR
        self.statusBar().showMessage("Ready - Open a PDF to begin")

    # -------------------------------------------------
    # OPEN PDF
    # -------------------------------------------------

    def open_pdf(self):

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open PDF",
            "",
            "PDF Files (*.pdf)"
        )

        if not file_path:
            return

        self.document.close()

        self.pdf_path = None
        self.current_page = 0
        self.search_results = []

        self.page_input.setValue(1)
        self.page_input.setMaximum(1)
        self.page_count_label.setText("/ 0")

        self.statusBar().showMessage("Loading PDF...")

        error = self.document.load(file_path)

        if error != QPdfDocument.Error.None_:
            QMessageBox.critical(
                self,
                "PDF Error",
                f"Could not load PDF.\nError: {error}"
            )
            self.statusBar().showMessage("Failed to load PDF")
            return

        self.pdf_path = file_path

        self.setWindowTitle(
            f"PDF Reader - {os.path.basename(file_path)}"
        )

        self.recent_list.insertItem(
            0,
            os.path.basename(file_path)
        )

    # -------------------------------------------------
    # PDF LOADING STATUS
    # -------------------------------------------------

    def on_document_status_changed(self, status):

        if status == QPdfDocument.Status.Ready:

            total_pages = self.document.pageCount()

            self.page_input.setMaximum(
                max(1, total_pages)
            )

            self.page_count_label.setText(
                f"/ {total_pages}"
            )

            self.current_page = 0
            self.page_input.setValue(1)

            self.pdf_view.pageNavigator().jump(
                0,
                QPointF(0, 0)
            )

            self.fit_page()

            self.statusBar().showMessage(
                f"PDF loaded successfully - {total_pages} pages"
            )

        elif status == QPdfDocument.Status.Error:

            self.statusBar().showMessage(
                "An error occurred while loading the PDF"
            )

    # -------------------------------------------------
    # PAGE NAVIGATION
    # -------------------------------------------------

    def update_page_display(self, page):

        if page < 0:
            return

        self.current_page = page

        self.page_input.blockSignals(True)
        self.page_input.setValue(page + 1)
        self.page_input.blockSignals(False)

    def previous_page(self):

        if self.document.status() != QPdfDocument.Status.Ready:
            return

        if self.current_page > 0:

            page = self.current_page - 1

            self.pdf_view.pageNavigator().jump(
                page,
                QPointF(0, 0)
            )

    def next_page(self):

        if self.document.status() != QPdfDocument.Status.Ready:
            return

        total_pages = self.document.pageCount()

        if self.current_page < total_pages - 1:

            page = self.current_page + 1

            self.pdf_view.pageNavigator().jump(
                page,
                QPointF(0, 0)
            )

    def go_to_page(self):

        if self.document.status() != QPdfDocument.Status.Ready:
            return

        page = self.page_input.value() - 1

        if 0 <= page < self.document.pageCount():

            self.pdf_view.pageNavigator().jump(
                page,
                QPointF(0, 0)
            )

    # -------------------------------------------------
    # ZOOM CONTROLS
    # -------------------------------------------------

    def zoom_in(self):

        current_zoom = self.pdf_view.zoomFactor()

        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.Custom
        )

        self.pdf_view.setZoomFactor(
            current_zoom * 1.2
        )

    def zoom_out(self):

        current_zoom = self.pdf_view.zoomFactor()

        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.Custom
        )

        self.pdf_view.setZoomFactor(
            max(0.2, current_zoom / 1.2)
        )

    def fit_page(self):

        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.FitInView
        )

    # -------------------------------------------------
    # COPY PDF PAGE TEXT
    # -------------------------------------------------

    def copy_page_text(self):

        if not self.pdf_path:
            return

        try:

            pdf = pymupdf.open(self.pdf_path)

            page = pdf.load_page(self.current_page)

            text = page.get_text()

            pdf.close()

            if not text.strip():

                QMessageBox.information(
                    self,
                    "No Text",
                    "No selectable text was found on this page."
                )
                return

            QApplication.clipboard().setText(text)

            self.statusBar().showMessage(
                "Page text copied to clipboard"
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Copy Error",
                str(error)
            )

    # -------------------------------------------------
    # SEARCH PDF
    # -------------------------------------------------

    def search_pdf(self):

        if not self.pdf_path:
            return

        query = self.search_input.text().strip()

        if not query:
            return

        try:

            pdf = pymupdf.open(self.pdf_path)

            self.search_results = []

            for page_number, page in enumerate(pdf):

                matches = page.search_for(query)

                if matches:
                    self.search_results.append(page_number)

            pdf.close()

            if self.search_results:

                first_result = self.search_results[0]

                self.pdf_view.pageNavigator().jump(
                    first_result,
                    QPointF(0, 0)
                )

                QMessageBox.information(
                    self,
                    "Search Results",
                    f"Found '{query}' on "
                    f"{len(self.search_results)} page(s)."
                )

            else:

                QMessageBox.information(
                    self,
                    "Search Results",
                    f"No results found for '{query}'."
                )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Search Error",
                str(error)
            )


# -------------------------------------------------
# APPLICATION ENTRY POINT
# -------------------------------------------------

if __name__ == "__main__":

    app = QApplication([])

    window = PDFReader()
    window.show()

    app.exec()
