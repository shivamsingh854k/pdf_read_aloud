
import re
import tempfile
from pathlib import Path

from piper import PiperVoice, SynthesisConfig
from PySide6.QtCore import QObject, Signal


class TTSService:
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
        language = language.lower()

        if language not in self.voice_models:
            raise ValueError("Unsupported language")

        if language not in self.voices:
            model_path = self.voice_models[language]

            if not model_path.exists():
                raise FileNotFoundError(str(model_path))

            self.voices[language] = PiperVoice.load(
                str(model_path)
            )

        return self.voices[language]

    @staticmethod
    def split_sentences(text):
        text = re.sub(r"\s+", " ", text).strip()

        if not text:
            return []

        sentences = re.split(
            r"(?<=[.!?।])\s+",
            text
        )

        return [
            sentence.strip()
            for sentence in sentences
            if sentence.strip()
        ]

    def generate_sentence_audio(
        self,
        sentence,
        voice,
        speed
    ):
        temporary_file = tempfile.NamedTemporaryFile(
            suffix=".wav",
            prefix="pdf_reader_",
            delete=False
        )

        output_path = temporary_file.name
        temporary_file.close()

        config = SynthesisConfig(
            length_scale=1.0 / speed
        )

        try:
            import wave

            with wave.open(output_path, "wb") as wav_file:
                voice.synthesize_wav(
                    sentence,
                    wav_file,
                    syn_config=config
                )

            return output_path

        except Exception:
            Path(output_path).unlink(missing_ok=True)
            raise

    def generate_audio_list(
        self,
        text,
        language="english",
        speed=1.0
    ):
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        if speed not in (0.75, 1.0, 1.5, 2.0):
            raise ValueError("Unsupported reading speed")

        sentences = self.split_sentences(text)

        if not sentences:
            raise ValueError("No readable sentences found")

        voice = self.load_voice(language)
        audio_items = []

        try:
            for sentence in sentences:
                audio_path = self.generate_sentence_audio(
                    sentence,
                    voice,
                    speed
                )

                audio_items.append(
                    (sentence, audio_path)
                )

            return audio_items

        except Exception:
            self.cleanup_audio(audio_items)
            raise

    @staticmethod
    def cleanup_audio(audio_items):
        for item in audio_items:
            try:
                Path(item[1]).unlink(missing_ok=True)
            except OSError:
                pass


class SpeechWorker(QObject):
    finished = Signal(object)
    error = Signal(str)

    def __init__(
        self,
        text,
        language="english",
        speed=1.0
    ):
        super().__init__()

        self.text = text
        self.language = language
        self.speed = speed

    def run(self):
        try:
            service = TTSService()

            audio_items = service.generate_audio_list(
                self.text,
                self.language,
                self.speed
            )

            self.finished.emit(audio_items)

        except Exception as error:
            self.error.emit(str(error))
