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


def _type(note, proposed="fall", labels=()):
    llm = FakeLlm({**GOOD, "type": proposed})
    body = {"transcript": note, "detections": [{"label": l, "confidence": 0.8} for l in labels]}
    return client({report.get_llm: lambda: llm}).post("/report", json=body).json()["proposal"]["type"]


def test_missing_ppe_is_not_reported_as_a_fall():
    for note in ["Deux agents sans casque sous la passerelle, risque de chute d'objets",
                 "Le monteur ne porte ni casque ni gants sur l'échafaudage",
                 "Il n'a pas de lunettes de protection",
                 "Agent sans son casque, pas de blessé",
                 "Workers are not wearing hard hats under the crane",
                 "عامل بدون خوذة قرب المضخة", "خدام بلا كاسك تحت الباسريل"]:
        assert _type(note) == "ppe", note
    assert _type("", labels=["no_helmet"]) == "ppe"  # photo seule


def test_a_real_fall_or_another_danger_keeps_its_type():
    for note in ["Un agent sans casque est tombé de l'échelle", "Travail en hauteur sans harnais",
                 "Garde-corps desserré sur la passerelle", "سقط عامل بدون خوذة", "Zone sans éclairage près du bac"]:
        assert _type(note) == "fall", note
    assert _type("Fuite sur la vanne, opérateur sans gants", proposed="leak") == "leak"
    assert _type("Le tube a failli tomber sur un agent sans casque", proposed="near_miss") == "near_miss"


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


def test_report_without_any_observation_does_not_invent_a_risk():
    c = client({report.get_llm: lambda: FakeLlm({**GOOD, "probability": 5, "consequence": 5})})
    p = c.post("/report", json={"transcript": "", "detections": []}).json()["proposal"]
    assert (p["probability"], p["consequence"]) == (1, 1)
    assert "à préciser" in p["risk_justification"]


def test_report_keeps_risk_when_there_is_evidence_and_asks_for_a_justification():
    llm = FakeLlm({**GOOD, "risk_justification": "Fuite active, opérateurs exposés."})
    p = client({report.get_llm: lambda: llm}).post("/report", json={"transcript": "fuite d'huile"}).json()["proposal"]
    assert (p["probability"], p["consequence"]) == (4, 3)
    assert p["risk_justification"] == "Fuite active, opérateurs exposés."
    assert "En cas de doute" in llm.calls[0][0]["content"]


def test_language_is_picked_among_allowed_ones(monkeypatch, tmp_path):
    import sys
    import types

    class Model:
        def detect_language(self, audio, vad_filter):
            return "es", 0.5, [("es", 0.5), ("fr", 0.3), ("ar", 0.15), ("en", 0.05)]

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(decode_audio=lambda p: b""))
    monkeypatch.setattr(service, "FORCED_LANGUAGE", None)
    monkeypatch.setattr(service, "ALLOWED_LANGUAGES", ["fr", "ar", "en"])
    t = service.WhisperTranscriber.__new__(service.WhisperTranscriber)
    t.model = Model()
    assert t.pick_language(str(tmp_path / "a.m4a")) == "fr"
    monkeypatch.setattr(service, "FORCED_LANGUAGE", "ar")
    assert t.pick_language("x") == "ar"


def test_report_proposes_the_place_and_lists_what_is_missing():
    llm = FakeLlm({**GOOD, "type": "other", "place": "", "missing": ["description", "bogus"]})
    p = client({report.get_llm: lambda: llm}).post("/report", json={"transcript": "il y a un souci"}).json()["proposal"]
    assert set(p["missing"]) == {"place", "type"}  # la description est remplie : pas à compléter
    llm2 = FakeLlm({**GOOD, "place": " pompe P-102, zone nord ", "missing": []})
    p2 = client({report.get_llm: lambda: llm2}).post("/report", json={"transcript": "fuite pompe P-102"}).json()["proposal"]
    assert p2["place"] == "pompe P-102, zone nord" and p2["missing"] == []
    assert "N'invente jamais de lieu" in llm.calls[0][0]["content"]


def test_report_always_estimates_the_severity_when_something_was_observed():
    llm = FakeLlm({**GOOD, "missing": ["severity", "place"]})
    p = client({report.get_llm: lambda: llm}).post("/report", json={"transcript": "fumée au bac 3"}).json()["proposal"]
    assert "severity" not in p["missing"]


def test_report_takes_the_place_from_the_note_when_the_llm_leaves_it_empty():
    llm = FakeLlm({**GOOD, "place": "", "missing": ["place", "type"]})
    note = "Il y a une fuite de gaz au niveau du derrick 2 au champ d el borna, deux ouvriers sont à proximité"
    p = client({report.get_llm: lambda: llm}).post("/report", json={"transcript": note}).json()["proposal"]
    assert p["place"] == "derrick 2 au champ d el borna"
    assert p["missing"] == []
    assert report.find_place("fumée près de la pompe P-101 et du bac 3") == "pompe P-101, bac 3"
    assert report.find_place("il y a un souci") == ""
    assert report.find_place("glissé dans l'escalier de la torchère, entorse") == "escalier de la torchère"
    assert report.find_place("câble provisoire près du forage SK-4.") == "forage SK-4"
    assert report.find_place("fuite au niveau de V-12") == "V-12"
    assert report.find_place("عامل في منطقة الحفر بدون خوذة") == "منطقة الحفر"
    assert report.find_place("worker on the drilling floor without helmet") == "floor"


def test_a_leak_needs_less_certainty_than_the_other_classes():
    assert detection.sure_enough("spill", 0.2) and not detection.sure_enough("spill", 0.1)
    assert detection.sure_enough("no_helmet", 0.4) and not detection.sure_enough("no_helmet", 0.2)


def test_a_piece_of_a_puddle_is_not_a_second_leak():
    whole = {"label": "spill", "confidence": 0.29, "box": [0.2, 0.5, 1.0, 1.0]}
    piece = {"label": "spill", "confidence": 0.37, "box": [0.8, 0.6, 0.98, 0.8]}
    other = {"label": "spill", "confidence": 0.2, "box": [0.0, 0.0, 0.1, 0.1]}
    person = {"label": "person", "confidence": 0.9, "box": [0.3, 0.6, 0.4, 0.9]}
    out = detection.one_box_per_leak([piece, person, whole, other])
    assert [(d["label"], d["confidence"], d["box"]) for d in out] == [
        ("person", 0.9, person["box"]), ("spill", 0.37, whole["box"]), ("spill", 0.2, other["box"])]
