
import wave
from pathlib import Path

from piper import PiperVoice


class TTSService:
    """Offline text-to-speech service using Piper."""

    def __init__(self):
        self.voice_directory = (
            Path(__file__).resolve().parents[1]
            / "resources"
            / "voices"
        )

        self.voices = {}

        self.voice_models = {
            "english": (
                self.voice_directory
                / "english"
                / "en_US-lessac-medium.onnx"
            ),
            "hindi": (
                self.voice_directory
                / "hindi"
                / "hi_IN-pratham-medium.onnx"
            ),
        }

    def load_voice(self, language):
        """Load a voice model and cache it for reuse."""

        language = language.lower()

        if language not in self.voice_models:
            raise ValueError(
                "Unsupported language. Use english or hindi."
            )

        if language not in self.voices:

            model_path = self.voice_models[language]

            if not model_path.exists():
                raise FileNotFoundError(
                    f"Voice model not found: {model_path}"
                )

            print(f"Loading {language} voice...")

            self.voices[language] = PiperVoice.load(
                str(model_path)
            )

            print(f"{language.capitalize()} voice loaded!")

        return self.voices[language]

    def generate_audio(
        self,
        text,
        language="english",
        output_path="speech.wav"
    ):
        """Convert text into a WAV audio file."""

        if not text or not text.strip():
            raise ValueError("Text cannot be empty.")

        voice = self.load_voice(language)

        output_path = Path(output_path)
        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with wave.open(str(output_path), "wb") as wav_file:

            voice.synthesize_wav(
                text,
                wav_file
            )

        print(f"Audio generated: {output_path}")

        return str(output_path)

import tempfile
from PySide6.QtCore import QObject, Signal


class SpeechWorker(QObject):
    finished = Signal(str)
    error = Signal(str)

    def __init__(self, text, language):
        super().__init__()
        self.text = text
        self.language = language

    def run(self):
        try:
            service = TTSService()

            output_path = (
                Path(tempfile.gettempdir())
                / f"pdf_reader_speech_{self.language}.wav"
            )

            result = service.generate_audio(
                self.text,
                self.language,
                str(output_path)
            )

            self.finished.emit(result)

        except Exception as error:
            self.error.emit(str(error))
