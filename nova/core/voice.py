"""Voice: listening (speech-to-text), speaking (text-to-speech) and the wake word.

Speech recognition uses Google's free web service (needs internet).
While the wake word is ON, short audio clips are sent to Google to check for
your assistant's name. Turn it off any time from the orb menu or settings.
"""
import queue
import threading
import time


class Voice:
    def __init__(self, language: str = "en-US"):
        self.language = language
        self.sr = None
        self.recognizer = None
        self.mic_lock = threading.Lock()
        self.speaking = threading.Event()
        self._wake_thread = None
        self._wake_stop = threading.Event()
        self._tts_queue = queue.Queue()
        self.tts_available = False
        try:
            import speech_recognition as sr
            self.sr = sr
            self.recognizer = sr.Recognizer()
            self.recognizer.dynamic_energy_threshold = True
        except ImportError:
            pass
        try:
            import pyttsx3  # noqa: F401
            self.tts_available = True
            threading.Thread(target=self._tts_loop, daemon=True).start()
        except ImportError:
            pass

    # ------------------------------------------------------------- listening
    @property
    def can_listen(self) -> bool:
        if self.recognizer is None:
            return False
        try:
            self.sr.Microphone.list_microphone_names()
            return True
        except Exception:  # noqa: BLE001 - no PyAudio / no microphone
            return False

    def listen_once(self, timeout: float = 7, phrase_limit: float = 25) -> str:
        """Records one sentence and returns the text ('' if nothing understood)."""
        if self.recognizer is None:
            return ""
        sr = self.sr
        with self.mic_lock:
            try:
                with sr.Microphone() as source:
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.4)
                    audio = self.recognizer.listen(source, timeout=timeout,
                                                   phrase_time_limit=phrase_limit)
                return self.recognizer.recognize_google(audio, language=self.language)
            except (sr.WaitTimeoutError, sr.UnknownValueError):
                return ""
            except Exception:  # noqa: BLE001
                return ""

    # ------------------------------------------------------------- wake word
    @staticmethod
    def match_wake(text: str, name: str):
        """If text contains the wake word near the start, return the words after it."""
        words = text.lower().replace(",", " ").replace(".", " ").split()
        name = name.lower().strip()
        for i, word in enumerate(words[:4]):
            if word == name:
                return " ".join(text.split()[i + 1:]).strip(" ,.")
        return None

    def start_wake_word(self, name: str, on_wake):
        """on_wake(rest_of_sentence) is called from a background thread."""
        if self.recognizer is None or (self._wake_thread and self._wake_thread.is_alive()):
            return
        self._wake_stop.clear()

        def loop():
            sr = self.sr
            while not self._wake_stop.is_set():
                if self.speaking.is_set() or not self.mic_lock.acquire(timeout=0.5):
                    time.sleep(0.3)
                    continue
                try:
                    with sr.Microphone() as source:
                        self.recognizer.adjust_for_ambient_noise(source, duration=0.3)
                        audio = self.recognizer.listen(source, timeout=4, phrase_time_limit=6)
                except Exception:  # noqa: BLE001
                    audio = None
                finally:
                    self.mic_lock.release()
                if audio is None or self._wake_stop.is_set():
                    continue
                try:
                    heard = self.recognizer.recognize_google(audio, language=self.language)
                except Exception:  # noqa: BLE001
                    continue
                rest = self.match_wake(heard, name)
                if rest is not None:
                    on_wake(rest)
                    time.sleep(1.0)

        self._wake_thread = threading.Thread(target=loop, daemon=True)
        self._wake_thread.start()

    def stop_wake_word(self):
        self._wake_stop.set()

    # -------------------------------------------------------------- speaking
    def say(self, text: str):
        if self.tts_available and text:
            self._tts_queue.put(text)

    def _tts_loop(self):
        import pyttsx3
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 185)
        except Exception:  # noqa: BLE001
            self.tts_available = False
            return
        while True:
            text = self._tts_queue.get()
            clean = text.replace("*", "").replace("#", "").replace("`", "")[:700]
            self.speaking.set()
            try:
                engine.say(clean)
                engine.runAndWait()
            except Exception:  # noqa: BLE001
                pass
            finally:
                self.speaking.clear()
