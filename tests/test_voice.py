import json
import io
import queue
import sys
import zipfile
from types import SimpleNamespace

import httpx
import pytest

from ham_linux import voice


def _model_archive(*, unsafe_path=None):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for folder in ("am", "conf", "graph"):
            archive.writestr(f"{voice._MODEL_NAME}/{folder}/", "")
        archive.writestr(
            unsafe_path or f"{voice._MODEL_NAME}/conf/model.conf",
            "model",
        )
    return buffer.getvalue()


def _mock_download(monkeypatch, archive, *, headers=None, url=None):
    class Response:
        status_code = 200

        def __init__(self):
            self.url = httpx.URL(url or voice._MODEL_URL)
            self.headers = headers or {"content-length": str(len(archive))}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def raise_for_status(self):
            pass

        def iter_raw(self, chunk_size):
            for offset in range(0, len(archive), min(chunk_size, 17)):
                yield archive[offset : offset + min(chunk_size, 17)]

    class Client:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def stream(self, method, request_url):
            assert method == "GET"
            assert request_url == voice._MODEL_URL
            return Response()

    monkeypatch.setattr(voice.httpx, "Client", Client)


def test_default_model_path_uses_per_user_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "linux-cache"))
    monkeypatch.setattr(voice.sys, "platform", "linux")
    assert voice.default_model_path() == (
        tmp_path / "linux-cache" / "ham-linux" / voice._MODEL_NAME
    )

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "windows-cache"))
    monkeypatch.setattr(voice.sys, "platform", "win32")
    assert voice.default_model_path() == (
        tmp_path / "windows-cache" / "Ham" / "cache" / voice._MODEL_NAME
    )


def test_download_default_model_streams_reports_progress_and_installs(
    monkeypatch, tmp_path
):
    archive = _model_archive()
    _mock_download(monkeypatch, archive)
    destination = tmp_path / voice._MODEL_NAME
    monkeypatch.setattr(voice, "default_model_path", lambda: destination)
    progress = []

    assert voice.download_default_model(
        lambda *values: progress.append(values)
    ) == destination
    assert (destination / "am").is_dir()
    assert (destination / "conf" / "model.conf").read_text() == "model"
    assert progress[-1] == (len(archive), len(archive))
    assert progress


def test_download_rejects_traversal_before_extracting(monkeypatch, tmp_path):
    archive = _model_archive(unsafe_path=f"{voice._MODEL_NAME}/../../outside")
    _mock_download(monkeypatch, archive)
    destination = tmp_path / voice._MODEL_NAME
    monkeypatch.setattr(voice, "default_model_path", lambda: destination)

    with pytest.raises(ValueError, match="unsafe path"):
        voice.download_default_model()
    assert not destination.exists()
    assert not (tmp_path / "outside").exists()


@pytest.mark.parametrize(
    ("limit_name", "message"),
    [
        ("_MAX_COMPRESSED_BYTES", "compressed size limit"),
        ("_MAX_UNCOMPRESSED_BYTES", "uncompressed size limit"),
    ],
)
def test_download_enforces_archive_size_limits(
    monkeypatch, tmp_path, limit_name, message
):
    archive = _model_archive()
    _mock_download(monkeypatch, archive)
    destination = tmp_path / voice._MODEL_NAME
    monkeypatch.setattr(voice, "default_model_path", lambda: destination)
    monkeypatch.setattr(voice, limit_name, 1)

    with pytest.raises(ValueError, match=message):
        voice.download_default_model()
    assert not destination.exists()


def test_download_rejects_non_https_redirect(monkeypatch, tmp_path):
    archive = _model_archive()
    _mock_download(monkeypatch, archive, url="http://alphacephei.com/model.zip")
    destination = tmp_path / voice._MODEL_NAME
    monkeypatch.setattr(voice, "default_model_path", lambda: destination)

    with pytest.raises(ValueError, match="HTTPS"):
        voice.download_default_model()
    assert not destination.exists()


def test_download_does_not_replace_existing_model(monkeypatch, tmp_path):
    destination = tmp_path / voice._MODEL_NAME
    destination.mkdir()
    existing = destination / "keep.txt"
    existing.write_text("existing")

    def unexpected_download(**_kwargs):
        raise AssertionError("existing model must not trigger a download")

    monkeypatch.setattr(voice.httpx, "Client", unexpected_download)
    monkeypatch.setattr(voice, "default_model_path", lambda: destination)
    assert voice.download_default_model() == destination
    assert existing.read_text() == "existing"


def test_download_returns_concurrent_installation_without_overwriting(
    monkeypatch, tmp_path
):
    archive = _model_archive()
    _mock_download(monkeypatch, archive)
    destination = tmp_path / voice._MODEL_NAME
    monkeypatch.setattr(voice, "default_model_path", lambda: destination)
    original_rename = voice.Path.rename

    def competing_install(source, target):
        if target == destination:
            assert (source / "am").is_dir()
            assert (source / "conf").is_dir()
            destination.mkdir()
            for folder in ("am", "conf", "graph"):
                (destination / folder).mkdir()
            (destination / "concurrent-install").write_text("complete")
            raise FileExistsError(destination)
        return original_rename(source, target)

    monkeypatch.setattr(voice.Path, "rename", competing_install)
    assert voice.download_default_model() == destination
    assert all((destination / folder).is_dir() for folder in ("am", "conf", "graph"))
    assert (destination / "concurrent-install").read_text() == "complete"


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
