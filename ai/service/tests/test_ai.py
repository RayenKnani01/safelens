import json
import os

os.environ["SAFELENS_AI_LAZY"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

import app as service  # noqa: E402
import detection  # noqa: E402
import report  # noqa: E402

GOOD = {
    "title": "Fuite d'huile sous la pompe P-102",
    "description": "Fuite d'huile importante observée sous la pompe P-102, zone de chargement.",
    "type": "leak", "probability": 4, "consequence": 3,
    "hazards": ["Sol glissant", " "], "actions": ["Isoler la pompe", "Absorber l'huile"], "questions": [],
}


class FakeLlm:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def chat_json(self, messages, schema):
        self.calls.append(messages)
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a if isinstance(a, str) else json.dumps(a)


class FakeDetector:
    def detect(self, path):
        assert os.path.getsize(path) > 0
        return {"width": 800, "height": 600, "detections": [
            {"label": "person", "confidence": 0.9, "box": [0, 0, 0.5, 1]},
            {"label": "no_helmet", "confidence": 0.81, "box": [0.1, 0, 0.2, 0.1]},
            {"label": "no_helmet", "confidence": 0.7, "box": [0.6, 0, 0.7, 0.1]},
        ]}


def client(overrides=None):
    service.app.dependency_overrides = overrides or {}
    return TestClient(service.app)


def teardown_function():
    service.app.dependency_overrides = {}


# ---------- /report ----------

def test_report_returns_validated_proposal_and_sends_context():
    llm = FakeLlm(GOOD)
    c = client({report.get_llm: lambda: llm})
    r = c.post("/report", json={"transcript": "fuite d'huile taht el pompe", "detections": [{"label": "spill", "confidence": 0.8}],
                                "place": "Zone B"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["proposal"]["type"] == "leak" and body["proposal"]["hazards"] == ["Sol glissant"]
    assert body["attempts"] == 1
    user_msg = llm.calls[0][1]["content"]
    assert "taht el pompe" in user_msg and "spill ×1" in user_msg and "Zone B" in user_msg
    assert "français" in llm.calls[0][0]["content"]


def test_report_retries_once_on_invalid_json_then_succeeds():
    llm = FakeLlm("pas du json", GOOD)
    r = client({report.get_llm: lambda: llm}).post("/report", json={"transcript": "x"})
    assert r.status_code == 200 and r.json()["attempts"] == 2
    assert "ne respecte pas" in llm.calls[1][-1]["content"]


def test_report_rejects_out_of_schema_twice():
    bad = dict(GOOD, probability=9)
    r = client({report.get_llm: lambda: FakeLlm(bad, bad)}).post("/report", json={"transcript": "x"})
    assert r.status_code == 502


def test_report_503_when_ollama_is_down():
    llm = FakeLlm(report.LlmUnavailable("Ollama injoignable"))
    r = client({report.get_llm: lambda: llm}).post("/report", json={"transcript": "x"})
    assert r.status_code == 503 and "Ollama" in r.json()["detail"]


def test_report_input_validation():
    c = client({report.get_llm: lambda: FakeLlm(GOOD)})
    assert c.post("/report", json={"detections": [{"label": "fire", "confidence": 3}]}).status_code == 422
    assert c.post("/report", json={"language": "de"}).status_code == 422


def test_arabic_language_requested_in_prompt():
    llm = FakeLlm(GOOD)
    client({report.get_llm: lambda: llm}).post("/report", json={"transcript": "x", "language": "ar"})
    assert "arabe" in llm.calls[0][0]["content"]


# ---------- /detect ----------

def test_detect_returns_boxes_counts_and_hazards():
    c = client({service._detector: lambda: FakeDetector()})
    r = c.post("/detect", files={"file": ("p.jpg", b"\xff\xd8\xff" + bytes(100), "image/jpeg")})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["counts"] == {"person": 1, "no_helmet": 2}
    assert b["hazards"] == ["Personne sans casque (×2)"]


def test_detect_503_until_model_is_trained(monkeypatch, tmp_path):
    monkeypatch.setattr(detection, "WEIGHTS", tmp_path / "absent.pt")
    detection.get_detector.cache_clear()
    r = client().post("/detect", files={"file": ("p.jpg", b"\xff\xd8\xff", "image/jpeg")})
    assert r.status_code == 503 and "absent" in r.json()["detail"]


def test_detect_empty_image():
    r = client({service._detector: lambda: FakeDetector()}).post("/detect", files={"file": ("p.jpg", b"", "image/jpeg")})
    assert r.status_code == 400


def test_health_reports_models():
    h = client().get("/health").json()
    assert "detector" in h and "llm" in h
