import os

os.environ["SAFELENS_AI_LAZY"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

import app as service  # noqa: E402
import assistant  # noqa: E402
import report  # noqa: E402
from test_ai import FakeLlm  # noqa: E402


class FakeEmbedder:
    model = "fake-embed"

    def __init__(self):
        self.calls = []

    def embed(self, texts):
        self.calls.append(texts)
        return [[float(len(t)), 1.0, 0.0] for t in texts]


def client(overrides):
    service.app.dependency_overrides = overrides
    return TestClient(service.app)


INCIDENTS = [
    {"reference": "INC-2026-0012", "title": "Fuite d'huile pompe P-102", "date": "2026-11-03", "site": "Champ d'Ashtart",
     "type": "leak", "severity": "high", "status": "closed", "text": "Fuite sous la pompe, zone balisée"},
    {"reference": "INC-2026-0019", "title": "Agent sans casque", "date": "2026-11-20", "site": "Champ d'El Borma",
     "type": "ppe", "severity": "medium", "status": "submitted", "text": ""},
]


def test_embed_returns_one_vector_per_text():
    e = FakeEmbedder()
    r = client({assistant.get_embedder: lambda: e}).post("/embed", json={"texts": ["fuite", "  "]}).json()
    assert r["model"] == "fake-embed" and r["dimensions"] == 3 and len(r["vectors"]) == 2
    assert e.calls[0][1] == "-"  # texte vide remplacé


def test_ask_answers_from_the_context_and_never_cites_unknown_references():
    llm = FakeLlm({"answer": "Deux incidents en novembre, dont une fuite à Ashtart.", "sources": ["INC-2026-0012", "INC-2099-0001"]})
    r = client({report.get_llm: lambda: llm}).post("/ask", json={"question": "Quels incidents en novembre ?", "incidents": INCIDENTS,
                                                                 "stats": "2 incidents en novembre"}).json()
    assert r["sources"] == ["INC-2026-0012"]
    assert "Ashtart" in r["answer"]
    prompt = llm.calls[0][1]["content"]
    assert "INC-2026-0019" in prompt and "2 incidents en novembre" in prompt


def test_monthly_summary_and_handover_are_structured():
    llm = FakeLlm(
        {"title": "Novembre : baisse des incidents", "overview": "12 incidents.", "highlights": ["Fuite INC-2026-0012", ""],
         "recommendations": ["Renforcer le port du casque à El Borma"]},
        {"summary": "Poste calme.", "in_progress": ["Remplacement vanne V-12"], "risks": ["Sol glissant au manifold"], "to_do": []},
    )
    c = client({report.get_llm: lambda: llm})
    s = c.post("/summary", json={"month": "novembre 2026", "stats": {"total": 12}, "incidents": INCIDENTS}).json()
    assert s["title"].startswith("Novembre") and s["highlights"] == ["Fuite INC-2026-0012"]
    h = c.post("/handover", json={"transcript": "On remplace la vanne V-12, attention sol glissant.", "site": "Ashtart"}).json()
    assert h["in_progress"] == ["Remplacement vanne V-12"] and h["to_do"] == []


def test_llm_down_gives_503():
    llm = FakeLlm(report.LlmUnavailable("Ollama injoignable"))
    r = client({report.get_llm: lambda: llm}).post("/handover", json={"transcript": "note"})
    assert r.status_code == 503
