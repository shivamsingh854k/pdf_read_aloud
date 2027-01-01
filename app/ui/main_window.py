
import os
import re
import html
from pathlib import Path

import pymupdf

from PySide6.QtCore import (
    Qt,
    QPointF,
    QThread,
    QUrl,
    QTimer,
)

from PySide6.QtGui import QColor, QTextCursor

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
    QTextBrowser,
)

from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView

from PySide6.QtMultimedia import (
    QMediaPlayer,
    QAudioOutput,
)

from app.services.tts_service import SpeechWorker


class PDFReader(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("PDF Reader")
        self.resize(1250, 850)

        # PDF
        self.document = QPdfDocument(self)
        self.pdf_path = None
        self.current_page = 0
        self.search_results = []

        # Speech state
        self.speech_thread = None
        self.speech_worker = None
        self.audio_items = []
        self.sentence_index = 0
        self.reading_page = 0
        self.stop_requested = False
        self.auto_reading = False
        self.start_sentence_index = 0

        # Audio player
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(1.0)

        self.media_player = QMediaPlayer(self)
        self.media_player.setAudioOutput(self.audio_output)

        self.media_player.mediaStatusChanged.connect(
            self.on_media_status_changed
        )

        self.document.statusChanged.connect(
            self.on_document_status_changed
        )

        self.create_ui()

    # -------------------------------------------------
    # USER INTERFACE
    # -------------------------------------------------

    def create_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(5, 5, 5, 5)

        # Toolbar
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
        self.page_input.valueChanged.connect(
            self.go_to_page
        )
        toolbar.addWidget(self.page_input)

        self.page_count_label = QLabel("/ 0")
        toolbar.addWidget(self.page_count_label)

        self.zoom_out_button = QPushButton("-")
        self.zoom_out_button.clicked.connect(self.zoom_out)
        toolbar.addWidget(self.zoom_out_button)

        self.zoom_in_button = QPushButton("+")
        self.zoom_in_button.clicked.connect(self.zoom_in)
        toolbar.addWidget(self.zoom_in_button)

        self.fit_button = QPushButton("Fit Page")
        self.fit_button.clicked.connect(self.fit_page)
        toolbar.addWidget(self.fit_button)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search in PDF...")
        self.search_input.returnPressed.connect(
            self.search_pdf
        )
        toolbar.addWidget(self.search_input)

        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.search_pdf)
        toolbar.addWidget(self.search_button)

        self.copy_button = QPushButton("Copy Page Text")
        self.copy_button.clicked.connect(
            self.copy_page_text
        )
        toolbar.addWidget(self.copy_button)

        main_layout.addLayout(toolbar)

        # Main splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Sidebar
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

        # PDF viewer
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

        # Reading text panel
        reading_frame = QFrame()
        reading_layout = QVBoxLayout(reading_frame)

        reading_layout.addWidget(
            QLabel("Currently Reading")
        )

        self.reading_text = QTextBrowser()
        self.reading_text.setMinimumHeight(100)
        self.reading_text.setMaximumHeight(170)
        self.reading_text.setOpenExternalLinks(False)

        reading_layout.addWidget(self.reading_text)

        main_layout.addWidget(reading_frame)

        # Read aloud controls
        player_frame = QFrame()
        player_layout = QHBoxLayout(player_frame)

        player_layout.addWidget(QLabel("Read Aloud:"))

        self.language_combo = QComboBox()
        self.language_combo.addItem("English", "english")
        self.language_combo.addItem("Hindi", "hindi")
        player_layout.addWidget(self.language_combo)

        player_layout.addWidget(QLabel("Speed:"))

        self.speed_combo = QComboBox()
        self.speed_combo.addItem("0.75x", 0.75)
        self.speed_combo.addItem("1x", 1.0)
        self.speed_combo.addItem("1.5x", 1.5)
        self.speed_combo.addItem("2x", 2.0)
        self.speed_combo.setCurrentIndex(1)
        player_layout.addWidget(self.speed_combo)

        self.play_button = QPushButton("Play")
        self.play_button.setEnabled(False)
        self.play_button.clicked.connect(
            self.play_read_aloud
        )
        player_layout.addWidget(self.play_button)

        self.pause_button = QPushButton("Pause")
        self.pause_button.setEnabled(False)
        self.pause_button.clicked.connect(
            self.pause_read_aloud
        )
        player_layout.addWidget(self.pause_button)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(
            self.stop_read_aloud
        )
        player_layout.addWidget(self.stop_button)

        main_layout.addWidget(player_frame)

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

        self.stop_read_aloud()

        self.pdf_path = None
        self.document.close()

        error = self.document.load(file_path)

        if error != QPdfDocument.Error.None_:
            QMessageBox.critical(
                self,
                "PDF Error",
                f"Could not load PDF.\nError: {error}"
            )
            return

        self.pdf_path = file_path
        self.current_page = 0
        self.search_results = []

        self.setWindowTitle(
            f"PDF Reader - {os.path.basename(file_path)}"
        )

        self.recent_list.insertItem(
            0,
            os.path.basename(file_path)
        )

    def on_document_status_changed(self, status):

        if status == QPdfDocument.Status.Ready:

            total_pages = self.document.pageCount()

            self.page_input.setMaximum(
                max(1, total_pages)
            )

            self.page_count_label.setText(
                f"/ {total_pages}"
            )

            self.page_input.setValue(1)

            self.pdf_view.pageNavigator().jump(
                0,
                QPointF(0, 0)
            )

            self.fit_page()

            self.play_button.setEnabled(
                total_pages > 0
            )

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

        if not self.pdf_path:
            return

        if self.current_page > 0:
            self.pdf_view.pageNavigator().jump(
                self.current_page - 1,
                QPointF(0, 0)
            )

    def next_page(self):

        if not self.pdf_path:
            return

        if self.current_page < self.document.pageCount() - 1:
            self.pdf_view.pageNavigator().jump(
                self.current_page + 1,
                QPointF(0, 0)
            )

    def go_to_page(self, value):

        if not self.pdf_path:
            return

        page = value - 1

        if 0 <= page < self.document.pageCount():
            self.pdf_view.pageNavigator().jump(
                page,
                QPointF(0, 0)
            )

    # -------------------------------------------------
    # ZOOM
    # -------------------------------------------------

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
            max(
                0.2,
                self.pdf_view.zoomFactor() / 1.2
            )
        )

    def fit_page(self):

        self.pdf_view.setZoomMode(
            QPdfView.ZoomMode.FitInView
        )

    # -------------------------------------------------
    # PDF TEXT
    # -------------------------------------------------

    def get_page_text(self, page_number):

        with pymupdf.open(self.pdf_path) as pdf:
            page = pdf.load_page(page_number)
            return page.get_text()

    def copy_page_text(self):

        if not self.pdf_path:
            return

        try:
            text = self.get_page_text(self.current_page)

            if not text.strip():
                QMessageBox.information(
                    self,
                    "No Text",
                    "No selectable text was found on this page."
                )
                return

            QApplication.clipboard().setText(text)

            self.statusBar().showMessage(
                "Page text copied to clipboard",
                3000
            )

        except Exception as error:
            QMessageBox.critical(
                self,
                "Copy Error",
                str(error)
            )

    # -------------------------------------------------
    # SEARCH
    # -------------------------------------------------

    def search_pdf(self):

        if not self.pdf_path:
            return

        query = self.search_input.text().strip()

        if not query:
            return

        try:
            results = []

            with pymupdf.open(self.pdf_path) as pdf:
                for page_number, page in enumerate(pdf):
                    if page.search_for(query):
                        results.append(page_number)

            self.search_results = results

            if results:
                self.pdf_view.pageNavigator().jump(
                    results[0],
                    QPointF(0, 0)
                )

                QMessageBox.information(
                    self,
                    "Search Results",
                    f"Found '{query}' on {len(results)} page(s)."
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
    # FIND FIRST VISIBLE TEXT
    # -------------------------------------------------

    def get_visible_start_text(self, page_number):

        """
        Uses the PDF viewer's vertical scrollbar to estimate
        the first visible vertical position on the selected page.

        If the position cannot be estimated, it safely starts
        from the beginning of the selected page.
        """

        with pymupdf.open(self.pdf_path) as pdf:

            page = pdf.load_page(page_number)
            blocks = page.get_text("blocks")

            if not blocks:
                return ""

            scrollbar = self.pdf_view.verticalScrollBar()

            scroll_value = scrollbar.value()
            zoom = max(
                0.1,
                self.pdf_view.zoomFactor()
            )

            page_top = 0

            for index in range(page_number):
                previous_page = pdf.load_page(index)
                page_top += (
                    previous_page.rect.height * zoom
                ) + 20

            visible_y = max(
                0,
                (scroll_value - page_top) / zoom
            )

            visible_blocks = [
                block for block in blocks
                if block[3] >= visible_y
            ]

            if not visible_blocks:
                visible_blocks = blocks

            visible_blocks.sort(
                key=lambda block: (block[1], block[0])
            )

            return "\n".join(
                block[4].strip()
                for block in visible_blocks
                if len(block) > 4 and block[4].strip()
            )

    # -------------------------------------------------
    # READ ALOUD
    # -------------------------------------------------

    def play_read_aloud(self):

        if not self.pdf_path:
            return

        # Resume if paused
        if (
            self.media_player.playbackState()
            == QMediaPlayer.PlaybackState.PausedState
        ):
            self.media_player.play()
            self.pause_button.setText("Pause")
            return

        # Do not start another generation thread
        if self.speech_thread is not None:
            return

        # Continue existing audio list if available
        if self.audio_items:
            self.play_current_sentence()
            return

        self.stop_requested = False
        self.auto_reading = True
        self.reading_page = self.current_page

        try:
            text = self.get_visible_start_text(
                self.reading_page
            )

            if not text.strip():
                QMessageBox.information(
                    self,
                    "No Text",
                    "No readable text was found in the visible area."
                )
                self.reset_speech_controls()
                return

            self.start_speech_generation(text)

        except Exception as error:
            QMessageBox.critical(
                self,
                "Read Aloud Error",
                str(error)
            )
            self.reset_speech_controls()

    def start_speech_generation(self, text):

        language = self.language_combo.currentData()
        speed = self.speed_combo.currentData()

        self.play_button.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.stop_button.setEnabled(True)

        self.statusBar().showMessage(
            f"Generating speech for page {self.reading_page + 1}..."
        )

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

    # -------------------------------------------------
    # SPEECH GENERATED
    # -------------------------------------------------

    def on_speech_generated(self, audio_items):

        if self.stop_requested:
            self.cleanup_audio_items(audio_items)
            return

        self.audio_items = audio_items
        self.sentence_index = 0

        if not self.audio_items:
            self.finish_reading()
            return

        self.play_current_sentence()

    def play_current_sentence(self):

        if self.stop_requested:
            return

        if self.sentence_index >= len(self.audio_items):
            self.finish_page()
            return

        sentence, audio_path = self.audio_items[
            self.sentence_index
        ]

        self.highlight_sentence(sentence)

        self.media_player.setSource(
            QUrl.fromLocalFile(audio_path)
        )

        self.media_player.play()

        self.play_button.setEnabled(False)
        self.pause_button.setEnabled(True)
        self.pause_button.setText("Pause")
        self.stop_button.setEnabled(True)

        self.statusBar().showMessage(
            f"Reading page {self.reading_page + 1} "
            f"- sentence {self.sentence_index + 1} "
            f"of {len(self.audio_items)}"
        )

    # -------------------------------------------------
    # BLUE SENTENCE HIGHLIGHT
    # -------------------------------------------------

    def highlight_sentence(self, active_sentence):

        parts = []

        for index, item in enumerate(self.audio_items):

            sentence = html.escape(item[0])

            if index == self.sentence_index:
                parts.append(
                    '<span style="'
                    'background-color:#1976D2;'
                    'color:white;'
                    'padding:3px;'
                    'border-radius:4px;'
                    '">'
                    f'{sentence}'
                    '</span>'
                )
            else:
                parts.append(
                    f'<span style="color:#999999;">{sentence}</span>'
                )

        self.reading_text.setHtml(
            "<div style='font-size:16px; line-height:1.7;'>"
            + " ".join(parts)
            + "</div>"
        )

        # Keep the active sentence visible
        cursor = self.reading_text.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.reading_text.setTextCursor(cursor)

        self.reading_text.ensureCursorVisible()

        # Keep the corresponding PDF page visible
        self.pdf_view.pageNavigator().jump(
            self.reading_page,
            QPointF(0, 0)
        )

    # -------------------------------------------------
    # AUDIO FINISHED
    # -------------------------------------------------

    def on_media_status_changed(self, status):

        if status == QMediaPlayer.MediaStatus.EndOfMedia:

            if self.stop_requested:
                return

            self.sentence_index += 1

            # Small pause between sentences
            QTimer.singleShot(
                350,
                self.play_current_sentence
            )

        elif status == QMediaPlayer.MediaStatus.InvalidMedia:

            if not self.stop_requested:
                self.on_speech_error(
                    "Unable to play the generated audio."
                )

    # -------------------------------------------------
    # PAGE FINISHED
    # -------------------------------------------------

    def finish_page(self):

        self.cleanup_audio_items(self.audio_items)
        self.audio_items = []

        if self.stop_requested:
            self.finish_reading()
            return

        next_page_number = self.reading_page + 1

        if next_page_number >= self.document.pageCount():
            self.finish_reading()
            self.statusBar().showMessage(
                "Finished reading the entire PDF."
            )
            return

        self.reading_page = next_page_number

        self.pdf_view.pageNavigator().jump(
            self.reading_page,
            QPointF(0, 0)
        )

        self.update_page_display(self.reading_page)

        # Give the PDF viewer time to update
        QTimer.singleShot(
            500,
            self.prepare_next_page
        )

    def prepare_next_page(self):

        if self.stop_requested:
            return

        try:
            text = self.get_page_text(self.reading_page)

            if not text.strip():
                self.finish_page()
                return

            self.start_speech_generation(text)

        except Exception as error:
            self.on_speech_error(str(error))

    # -------------------------------------------------
    # PAUSE / RESUME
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
    # STOP
    # -------------------------------------------------

    def stop_read_aloud(self):

        self.stop_requested = True
        self.auto_reading = False

        self.media_player.stop()

        if self.audio_items:
            self.cleanup_audio_items(self.audio_items)
            self.audio_items = []

        if self.speech_thread is not None:
            self.statusBar().showMessage(
                "Stopping speech generation..."
            )
            return

        self.reset_speech_controls()

        self.reading_text.clear()

        self.statusBar().showMessage(
            "Reading stopped"
        )

    # -------------------------------------------------
    # ERROR
    # -------------------------------------------------

    def on_speech_error(self, message):

        self.cleanup_audio_items(self.audio_items)
        self.audio_items = []

        self.stop_requested = True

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
    # CLEANUP
    # -------------------------------------------------

    @staticmethod
    def cleanup_audio_items(audio_items):

        for item in audio_items:
            try:
                Path(item[1]).unlink(missing_ok=True)
            except OSError:
                pass

    def cleanup_speech_thread(self):

        thread = self.speech_thread

        self.speech_thread = None
        self.speech_worker = None

        if thread is not None:
            thread.deleteLater()

        if self.stop_requested:
            self.reset_speech_controls()

    def finish_reading(self):

        self.cleanup_audio_items(self.audio_items)
        self.audio_items = []

        self.auto_reading = False
        self.stop_requested = False

        self.reset_speech_controls()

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
    # CLOSE APPLICATION
    # -------------------------------------------------

    def closeEvent(self, event):

        self.stop_requested = True
        self.media_player.stop()

        self.cleanup_audio_items(self.audio_items)
        self.audio_items = []

        if self.speech_thread is not None:

            self.speech_thread.quit()

            if not self.speech_thread.wait(5000):

                event.ignore()

                QMessageBox.warning(
                    self,
                    "Speech Processing",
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
