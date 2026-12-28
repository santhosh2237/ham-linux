from __future__ import annotations

import json
import os
import queue
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Callable

import httpx


_MODEL_NAME = "vosk-model-small-en-us-0.15"
_MODEL_URL = f"https://alphacephei.com/vosk/models/{_MODEL_NAME}.zip"
_MAX_COMPRESSED_BYTES = 100 * 1024 * 1024
_MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
_MAX_ARCHIVE_ENTRIES = 20_000


def default_model_path() -> Path:
    """Return the per-user cache location for the official small English model."""
    if sys.platform == "win32":
        cache_root = Path(
            os.environ.get("LOCALAPPDATA")
            or Path.home() / "AppData" / "Local"
        )
        return cache_root / "Ham" / "cache" / _MODEL_NAME

    cache_root = Path(
        os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    )
    return cache_root / "ham-linux" / _MODEL_NAME


def _validate_archive(archive: zipfile.ZipFile) -> None:
    entries = archive.infolist()
    if len(entries) > _MAX_ARCHIVE_ENTRIES:
        raise ValueError("Vosk model archive contains too many entries")

    total_size = 0
    seen_paths = set()
    for entry in entries:
        name = entry.filename
        path = PurePosixPath(name)
        windows_path = PureWindowsPath(name)
        parts = path.parts
        if (
            not name
            or "\x00" in name
            or "\\" in name
            or path.is_absolute()
            or windows_path.is_absolute()
            or windows_path.drive
            or any(part in ("", ".", "..") for part in parts)
            or any(":" in part for part in parts)
            or not parts
            or parts[0] != _MODEL_NAME
        ):
            raise ValueError("Vosk model archive contains an unsafe path")

        normalized = str(path)
        normalized_key = normalized.casefold()
        if normalized_key in seen_paths:
            raise ValueError("Vosk model archive contains duplicate paths")
        seen_paths.add(normalized_key)

        mode = entry.external_attr >> 16
        if mode and (mode & 0o170000) == 0o120000:
            raise ValueError("Vosk model archive contains a symbolic link")
        total_size += entry.file_size
        if total_size > _MAX_UNCOMPRESSED_BYTES:
            raise ValueError("Vosk model archive exceeds the uncompressed size limit")


def download_default_model(
    progress: Callable[[int, int | None], None] | None = None,
) -> Path:
    """Download and install the model after the caller has obtained user consent."""
    destination = default_model_path()
    if destination.exists():
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp_dir:
        temp_root = Path(temp_dir)
        archive_path = temp_root / "model.zip"
        downloaded = 0
        with httpx.Client(timeout=60.0, follow_redirects=True) as client:
            with client.stream("GET", _MODEL_URL) as response:
                response.raise_for_status()
                if response.url.scheme != "https":
                    raise ValueError("Vosk model download must use HTTPS")

                content_length = response.headers.get("content-length")
                total = int(content_length) if content_length and content_length.isdigit() else None
                if total is not None and total > _MAX_COMPRESSED_BYTES:
                    raise ValueError("Vosk model archive exceeds the compressed size limit")

                with archive_path.open("wb") as archive_file:
                    for chunk in response.iter_raw(chunk_size=64 * 1024):
                        if not chunk:
                            continue
                        downloaded += len(chunk)
                        if downloaded > _MAX_COMPRESSED_BYTES:
                            raise ValueError("Vosk model archive exceeds the compressed size limit")
                        archive_file.write(chunk)
                        if progress is not None:
                            progress(downloaded, total)

        if total is not None and downloaded != total:
            raise ValueError("Vosk model download was incomplete")

        extracted_root = temp_root / "extracted"
        extracted_root.mkdir()
        with zipfile.ZipFile(archive_path) as archive:
            _validate_archive(archive)
            archive.extractall(extracted_root)

        extracted_model = extracted_root / _MODEL_NAME
        if not extracted_model.is_dir() or any(
            not (extracted_model / folder).is_dir()
            for folder in ("am", "conf", "graph")
        ):
            raise ValueError("Downloaded archive does not contain a valid Vosk model")

        try:
            extracted_model.rename(destination)
        except FileExistsError:
            return destination

    return destination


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
