
import re
import wave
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

    def generate_audio(
        self,
        text,
        language="english",
        output_path="speech.wav",
        speed=1.0
    ):

        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        if speed not in (0.75, 1.0, 1.5, 2.0):
            raise ValueError("Unsupported reading speed")

        voice = self.load_voice(language)

        # Piper: lower length_scale means faster speech.
        config = SynthesisConfig(
            length_scale=1.0 / speed
        )

        # Split text at sentence endings.
        sentences = re.split(
            r'(?<=[.!?।])\s+',
            text.strip()
        )

        sentences = [
            sentence.strip()
            for sentence in sentences
            if sentence.strip()
        ]

        output_path = Path(output_path)
        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # Temporary WAV files for individual sentences.
        temporary_files = []

        try:

            with wave.open(str(output_path), "wb") as final_wav:

                format_set = False

                for sentence in sentences:

                    temp_file = tempfile.NamedTemporaryFile(
                        suffix=".wav",
                        delete=False
                    )

                    temp_path = Path(temp_file.name)
                    temp_file.close()

                    temporary_files.append(temp_path)

                    with wave.open(str(temp_path), "wb") as wav_file:

                        voice.synthesize_wav(
                            sentence,
                            wav_file,
                            syn_config=config
                        )

                    with wave.open(str(temp_path), "rb") as sentence_wav:

                        if not format_set:

                            final_wav.setparams(
                                sentence_wav.getparams()
                            )

                            format_set = True

                        audio_frames = sentence_wav.readframes(
                            sentence_wav.getnframes()
                        )

                        final_wav.writeframesraw(audio_frames)

                        # Add 500 ms silence after each sentence.
                        if sentence != sentences[-1]:

                            silence_frames = int(
                                sentence_wav.getframerate() * 0.5
                            )

                            silence = (
                                b"\x00"
                                * silence_frames
                                * sentence_wav.getnchannels()
                                * sentence_wav.getsampwidth()
                            )

                            final_wav.writeframesraw(silence)

            return str(output_path)

        finally:

            for temp_path in temporary_files:

                if temp_path.exists():
                    temp_path.unlink()


class SpeechWorker(QObject):

    finished = Signal(str)
    error = Signal(str)

    def __init__(self, text, language, speed=1.0):

        super().__init__()

        self.text = text
        self.language = language
        self.speed = speed

    def run(self):

        try:

            service = TTSService()

            temp_file = tempfile.NamedTemporaryFile(
                suffix=".wav",
                prefix="pdf_reader_",
                delete=False
            )

            output_path = temp_file.name
            temp_file.close()

            result = service.generate_audio(
                self.text,
                self.language,
                output_path,
                self.speed
            )

            self.finished.emit(result)

        except Exception as error:

            self.error.emit(str(error))
