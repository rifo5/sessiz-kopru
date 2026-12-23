"""
ASR (Automatic Speech Recognition) Modülü
Hekimin konuşmasını metne çevirir.
SpeechRecognition kütüphanesi ile çevrimdışı/online çalışır.
"""

import io
import asyncio
from typing import Optional

try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False

try:
    import wave
    WAVE_AVAILABLE = True
except ImportError:
    WAVE_AVAILABLE = False


class ASRProcessor:
    def __init__(self):
        self.recognizer = None
        if SR_AVAILABLE:
            self.recognizer = sr.Recognizer()
            self.recognizer.energy_threshold = 300
            self.recognizer.dynamic_energy_threshold = True

    async def transcribe(self, audio_bytes: bytes, sample_rate: int = 16000) -> str:
        if not SR_AVAILABLE or not self.recognizer:
            return "[ASR modülü kurulu değil. SpeechRecognition paketi gereklidir.]"

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._sync_transcribe, audio_bytes, sample_rate)

    def _sync_transcribe(self, audio_bytes: bytes, sample_rate: int) -> str:
        try:
            wav_io = io.BytesIO()
            with wave.open(wav_io, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(audio_bytes)
            wav_io.seek(0)

            with sr.AudioFile(wav_io) as source:
                audio_data = self.recognizer.record(source)

            text = self.recognizer.recognize_google(audio_data, language="tr-TR")
            return text
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as e:
            return f"[ASR servisi hatası: {e}]"
        except Exception as e:
            return f"[Transkripsiyon hatası: {e}]"

    async def transcribe_from_microphone(self, timeout: float = 5.0) -> str:
        """Mikrofon girişinden ses alır ve metne çevirir."""
        if not SR_AVAILABLE:
            return "[SpeechRecognition kurulu değil]"

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._sync_mic_transcribe, timeout)

    def _sync_mic_transcribe(self, timeout: float) -> str:
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=10)
            return self.recognizer.recognize_google(audio, language="tr-TR")
        except sr.WaitTimeoutError:
            return ""
        except sr.UnknownValueError:
            return ""
        except Exception as e:
            return f"[Mikrofon hatası: {e}]"
