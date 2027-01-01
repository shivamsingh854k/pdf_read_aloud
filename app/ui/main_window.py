
import os
import pymupdf

from PySide6.QtCore import Qt, QPointF, QThread, QUrl, QTimer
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
    QComboBox,
)

from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput

from app.services.tts_service import SpeechWorker


class PDFReader(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("PDF Reader")
        self.resize(1200, 800)

        # PDF VARIABLES
        self.document = QPdfDocument(self)
        self.pdf_path = None
        self.current_page = 0
        self.search_results = []

        # SPEECH VARIABLES
        self.speech_thread = None
        self.speech_worker = None
        self.speech_audio_path = None
        self.stop_requested = False
        self.auto_reading = False

        # AUDIO PLAYER
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(1.0)

        self.media_player = QMediaPlayer(self)
        self.media_player.setAudioOutput(self.audio_output)

        self.media_player.mediaStatusChanged.connect(
            self.on_media_status_changed
        )

        # PDF STATUS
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

        # -------------------------------------------------
        # READ ALOUD PANEL
        # -------------------------------------------------

        read_aloud_frame = QFrame()
        read_aloud_layout = QHBoxLayout(read_aloud_frame)

        read_aloud_layout.addWidget(QLabel("Read Aloud:"))

        # LANGUAGE SELECTION
        self.language_combo = QComboBox()
        self.language_combo.addItem("English", "english")
        self.language_combo.addItem("Hindi", "hindi")

        read_aloud_layout.addWidget(self.language_combo)

        # READING SPEED
        read_aloud_layout.addWidget(QLabel("Speed:"))

        self.speed_combo = QComboBox()

        self.speed_combo.addItem("0.75x", 0.75)
        self.speed_combo.addItem("1x", 1.0)
        self.speed_combo.addItem("1.5x", 1.5)
        self.speed_combo.addItem("2x", 2.0)

        self.speed_combo.setCurrentIndex(1)

        read_aloud_layout.addWidget(self.speed_combo)

        # PLAY BUTTON
        self.play_button = QPushButton("Play")
        self.play_button.setEnabled(False)
        self.play_button.clicked.connect(self.play_read_aloud)

        read_aloud_layout.addWidget(self.play_button)

        # PAUSE BUTTON
        self.pause_button = QPushButton("Pause")
        self.pause_button.setEnabled(False)
        self.pause_button.clicked.connect(self.pause_read_aloud)

        read_aloud_layout.addWidget(self.pause_button)

        # STOP BUTTON
        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_read_aloud)

        read_aloud_layout.addWidget(self.stop_button)

        read_aloud_layout.addStretch()

        main_layout.addWidget(read_aloud_frame, 0)

        # STATUS BAR
        self.statusBar().showMessage(
            "Ready - Open a PDF to begin"
        )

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

        # STOP EXISTING AUDIO
        self.auto_reading = False
        self.stop_requested = True
        self.media_player.stop()

        self.pdf_path = None

        self.play_button.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.stop_button.setEnabled(False)

        self.document.close()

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
        self.stop_requested = False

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

            self.page_input.setMaximum(max(1, total_pages))
            self.page_count_label.setText(f"/ {total_pages}")

            self.current_page = 0
            self.page_input.setValue(1)

            self.pdf_view.pageNavigator().jump(
                0,
                QPointF(0, 0)
            )

            self.fit_page()

            self.play_button.setEnabled(total_pages > 0)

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
    # READ ALOUD - PLAY
    # -------------------------------------------------

    def play_read_aloud(self):

        if not self.pdf_path:
            return

        # RESUME IF PAUSED
        if (
            self.media_player.playbackState()
            == QMediaPlayer.PlaybackState.PausedState
        ):

            self.media_player.play()

            self.pause_button.setText("Pause")

            self.statusBar().showMessage(
                "Reading page aloud..."
            )

            return

        # DON'T START TWICE
        if self.speech_thread is not None:
            return

        if (
            self.media_player.playbackState()
            == QMediaPlayer.PlaybackState.PlayingState
        ):
            return

        try:

            # EXTRACT CURRENT PAGE TEXT
            pdf = pymupdf.open(self.pdf_path)

            page = pdf.load_page(self.current_page)
            text = page.get_text()

            pdf.close()

            # SKIP EMPTY PAGES DURING AUTOMATIC READING
            if not text.strip():

                if self.auto_reading:

                    self.statusBar().showMessage(
                        f"Page {self.current_page + 1} has no readable text. Skipping..."
                    )

                    self.schedule_next_page()

                else:

                    QMessageBox.information(
                        self,
                        "No Text",
                        "No readable text found on this page."
                    )

                return

            language = self.language_combo.currentData()
            speed = self.speed_combo.currentData()

            self.stop_requested = False
            self.auto_reading = True

            self.play_button.setEnabled(False)
            self.pause_button.setEnabled(False)
            self.stop_button.setEnabled(True)

            self.statusBar().showMessage(
                f"Generating speech for page {self.current_page + 1}..."
            )

            # CREATE BACKGROUND THREAD
            self.speech_thread = QThread(self)

            self.speech_worker = SpeechWorker(
                text,
                language,
                speed
            )

            self.speech_worker.moveToThread(
                self.speech_thread
            )

            self.speech_thread.started.connect(
                self.speech_worker.run
            )

            self.speech_worker.finished.connect(
                self.on_speech_generated
            )

            self.speech_worker.error.connect(
                self.on_speech_error
            )

            self.speech_worker.finished.connect(
                self.speech_thread.quit
            )

            self.speech_worker.error.connect(
                self.speech_thread.quit
            )

            self.speech_thread.finished.connect(
                self.speech_worker.deleteLater
            )

            self.speech_thread.finished.connect(
                self.cleanup_speech_thread
            )

            self.speech_thread.start()

        except Exception as error:

            self.auto_reading = False

            QMessageBox.critical(
                self,
                "Read Aloud Error",
                str(error)
            )

            self.reset_speech_controls()

    # -------------------------------------------------
    # AUTOMATIC NEXT PAGE
    # -------------------------------------------------

    def schedule_next_page(self):

        if not self.auto_reading or not self.pdf_path:
            return

        total_pages = self.document.pageCount()
        next_page = self.current_page + 1

        if next_page >= total_pages:

            self.auto_reading = False
            self.reset_speech_controls()

            self.statusBar().showMessage(
                "Finished reading the entire PDF"
            )

            return

        # MOVE TO NEXT PAGE
        self.current_page = next_page

        self.pdf_view.pageNavigator().jump(
            next_page,
            QPointF(0, 0)
        )

        self.statusBar().showMessage(
            f"Preparing page {next_page + 1}..."
        )

        # SHORT BREAK BETWEEN PAGES
        QTimer.singleShot(
            700,
            self.play_read_aloud
        )

    # -------------------------------------------------
    # SPEECH GENERATED
    # -------------------------------------------------

    def on_speech_generated(self, audio_path):

        self.speech_audio_path = audio_path

        if self.stop_requested:

            self.auto_reading = False
            self.reset_speech_controls()

            self.statusBar().showMessage(
                "Reading stopped"
            )

            return

        self.media_player.setSource(
            QUrl.fromLocalFile(audio_path)
        )

        self.media_player.play()

        self.play_button.setEnabled(True)
        self.play_button.setText("Play")

        self.pause_button.setEnabled(True)
        self.pause_button.setText("Pause")

        self.stop_button.setEnabled(True)

        self.statusBar().showMessage(
            f"Reading page {self.current_page + 1} aloud..."
        )

    # -------------------------------------------------
    # SPEECH ERROR
    # -------------------------------------------------

    def on_speech_error(self, message):

        self.auto_reading = False

        self.reset_speech_controls()

        QMessageBox.critical(
            self,
            "Speech Error",
            message
        )

        self.statusBar().showMessage(
            "Speech generation failed"
        )

    # -------------------------------------------------
    # PAUSE AND RESUME
    # -------------------------------------------------

    def pause_read_aloud(self):

        state = self.media_player.playbackState()

        if state == QMediaPlayer.PlaybackState.PlayingState:

            self.media_player.pause()

            self.pause_button.setText("Resume")

            self.statusBar().showMessage(
                "Speech paused"
            )

        elif state == QMediaPlayer.PlaybackState.PausedState:

            self.media_player.play()

            self.pause_button.setText("Pause")

            self.statusBar().showMessage(
                "Reading page aloud..."
            )

    # -------------------------------------------------
    # STOP READING
    # -------------------------------------------------

    def stop_read_aloud(self):

        self.auto_reading = False
        self.stop_requested = True

        self.media_player.stop()

        if self.speech_thread is not None:

            self.statusBar().showMessage(
                "Stopping speech generation..."
            )

            self.play_button.setEnabled(False)
            self.pause_button.setEnabled(False)
            self.stop_button.setEnabled(False)

            return

        self.reset_speech_controls()

        self.statusBar().showMessage(
            "Reading stopped"
        )

    # -------------------------------------------------
    # RESET SPEECH CONTROLS
    # -------------------------------------------------

    def reset_speech_controls(self):

        self.play_button.setText("Play")

        self.play_button.setEnabled(
            self.pdf_path is not None
            and self.document.status() == QPdfDocument.Status.Ready
        )

        self.pause_button.setText("Pause")
        self.pause_button.setEnabled(False)

        self.stop_button.setEnabled(False)

    # -------------------------------------------------
    # AUDIO PLAYBACK FINISHED
    # -------------------------------------------------

    def on_media_status_changed(self, status):

        if status == QMediaPlayer.MediaStatus.EndOfMedia:

            if self.auto_reading and self.pdf_path:

                self.schedule_next_page()

            else:

                self.reset_speech_controls()

                self.statusBar().showMessage(
                    "Finished reading current page"
                )

        elif status == QMediaPlayer.MediaStatus.InvalidMedia:

            self.auto_reading = False

            self.reset_speech_controls()

            self.statusBar().showMessage(
                "Unable to play generated audio"
            )

    # -------------------------------------------------
    # CLEANUP SPEECH THREAD
    # -------------------------------------------------

    def cleanup_speech_thread(self):

        thread = self.speech_thread

        self.speech_worker = None
        self.speech_thread = None

        if thread is not None:
            thread.deleteLater()

        if self.stop_requested:

            self.reset_speech_controls()

    # -------------------------------------------------
    # APPLICATION CLOSE
    # -------------------------------------------------

    def closeEvent(self, event):

        self.auto_reading = False
        self.stop_requested = True

        self.media_player.stop()

        if self.speech_thread is not None:

            self.speech_thread.quit()

            if not self.speech_thread.wait(3000):

                event.ignore()

                QMessageBox.warning(
                    self,
                    "Speech is processing",
                    "Please wait for speech generation to finish."
                )

                return

        event.accept()


# -------------------------------------------------
# APPLICATION ENTRY POINT
# -------------------------------------------------

if __name__ == "__main__":

    import sys

    app = QApplication(sys.argv)

    window = PDFReader()
    window.show()

    sys.exit(app.exec())
