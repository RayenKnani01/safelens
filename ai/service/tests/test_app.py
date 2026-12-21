import os

os.environ["SAFELENS_AI_LAZY"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

import app as service  # noqa: E402


class FakeTranscriber:
    def __init__(self):
        self.paths = []

    def transcribe(self, path, language=None):
        self.paths.append(path)
        self.languages = getattr(self, "languages", []) + [language]
        assert os.path.getsize(path) > 0
        return {"text": "fuite sur la vanne", "language": "fr", "duration": 2.5, "segments": []}


def client(fake):
    service.app.dependency_overrides = {service.get_transcriber: lambda: fake}
    return TestClient(service.app)


def test_health_does_not_load_the_model():
    r = TestClient(service.app).get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["loaded"] is False


def test_transcribe_returns_text_and_cleans_temp_file():
    fake = FakeTranscriber()
    c = client(fake)
    r = c.post("/transcribe", files={"file": ("note.m4a", b"\x00" * 1000, "audio/mp4")})
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == "fuite sur la vanne" and body["language"] == "fr"
    assert "processing_seconds" in body
    assert fake.paths[0].endswith(".m4a") and not os.path.exists(fake.paths[0])


def test_empty_and_too_big():
    c = client(FakeTranscriber())
    assert c.post("/transcribe", files={"file": ("e.wav", b"", "audio/wav")}).status_code == 400
    old = service.MAX_AUDIO_BYTES
    service.MAX_AUDIO_BYTES = 10
    try:
        assert c.post("/transcribe", files={"file": ("b.wav", b"x" * 11, "audio/wav")}).status_code == 413
    finally:
        service.MAX_AUDIO_BYTES = old


def test_unreadable_audio_gives_422():
    class Broken:
        def transcribe(self, path, language=None):
            raise RuntimeError("codec inconnu")

    c = client(Broken())
    r = c.post("/transcribe", files={"file": ("x.ogg", b"abc", "audio/ogg")})
    assert r.status_code == 422 and "codec" in r.json()["detail"]


def test_transcribe_uses_the_language_chosen_by_the_inspector():
    fake = FakeTranscriber()
    c = client(fake)
    assert c.post("/transcribe", files={"file": ("n.m4a", b"abc", "audio/mp4")}, data={"language": "AR"}).status_code == 200
    assert c.post("/transcribe", files={"file": ("n.m4a", b"abc", "audio/mp4")}).status_code == 200
    assert fake.languages == ["ar", None]
    r = c.post("/transcribe", files={"file": ("n.m4a", b"abc", "audio/mp4")}, data={"language": "de"})
    assert r.status_code == 400
