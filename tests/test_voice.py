import json
import queue
import sys
from types import SimpleNamespace

from ham_linux import voice


def test_listen_once_uses_remaining_deadline_for_silent_stream(monkeypatch):
    observed_timeouts = []

    class SilentQueue:
        def get(self, timeout=None):
            observed_timeouts.append(timeout)
            if timeout is None:
                raise AssertionError("audio queue read must have a deadline")
            raise queue.Empty

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    class Recognizer:
        def __init__(self, *_args):
            pass

        def AcceptWaveform(self, _data):
            pass

        def FinalResult(self):
            return json.dumps({"text": ""})

    monkeypatch.setitem(
        sys.modules,
        "sounddevice",
        SimpleNamespace(RawInputStream=lambda **_kwargs: Stream()),
    )
    monkeypatch.setitem(
        sys.modules,
        "vosk",
        SimpleNamespace(Model=lambda _path: object(), KaldiRecognizer=Recognizer),
    )
    monkeypatch.setattr(voice.queue, "Queue", SilentQueue)

    assert voice.listen_once("model", seconds=0.25) == ""
    assert len(observed_timeouts) == 1
    assert 0 < observed_timeouts[0] <= 0.25
