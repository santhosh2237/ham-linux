import json
import queue


def transcribe_file(path: str, model_path: str) -> str:
    from vosk import Model, KaldiRecognizer
    import wave

    model = Model(model_path)
    with wave.open(path, "rb") as audio:
        recognizer = KaldiRecognizer(model, audio.getframerate())
        text = []
        while True:
            data = audio.readframes(4000)
            if not data:
                break
            if recognizer.AcceptWaveform(data):
                result = json.loads(recognizer.Result())
                if result.get("text"):
                    text.append(result["text"])
        text.append(json.loads(recognizer.FinalResult()).get("text", ""))
    return " ".join(part for part in text if part).strip()


def listen_once(model_path: str, seconds: float = 5.0) -> str:
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model

    model = Model(model_path)
    recognizer = KaldiRecognizer(model, 16000)
    audio_queue = queue.Queue()

    def callback(indata, _frames, _time, _status):
        audio_queue.put(bytes(indata))

    with sd.RawInputStream(
        samplerate=16000,
        blocksize=8000,
        dtype="int16",
        channels=1,
        callback=callback,
    ):
        import time
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            remaining = end - time.monotonic()
            if remaining <= 0:
                break
            try:
                data = audio_queue.get(timeout=remaining)
            except queue.Empty:
                break
            recognizer.AcceptWaveform(data)
    return json.loads(recognizer.FinalResult()).get("text", "").strip()
