import queue
import threading

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000   # fréquence attendue par Whisper


class SpeechToText:
    def __init__(self, model_size="small"):
        self.model_size = model_size
        self.events = queue.Queue()    # ("transcript", texte) ou ("error", message)
        self.recording = False
        self.transcribing = False
        self._model = None
        self._stream = None
        self._chunks = []

    def start(self):
        self._chunks = []
        try:
            self._stream = sd.InputStream(
                samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                callback=lambda data, *_: self._chunks.append(data.copy()),
            )
            self._stream.start()
            self.recording = True
        except Exception as e:
            self.events.put(("error", f"Micro indisponible : {e}"))

    def stop(self):
        if not self.recording:
            return
        self._stream.stop()
        self._stream.close()
        self.recording = False
        self.transcribing = True
        threading.Thread(target=self._transcribe, daemon=True).start()

    def _transcribe(self):
        try:
            if not self._chunks:
                raise ValueError("Aucun son enregistré.")
            audio = np.concatenate(self._chunks).flatten()
            if self._model is None:    # chargé une seule fois, sur le processeur
                self._model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
            segments, _ = self._model.transcribe(
                audio, language="fr", vad_filter=True,
                initial_prompt="Morpion, puissance 4, gomoku, ligne, colonne.",
            )
            text = " ".join(s.text.strip() for s in segments)
            self.events.put(("transcript", text))
        except Exception as e:
            self.events.put(("error", f"Transcription impossible : {e}"))
        finally:
            self.transcribing = False