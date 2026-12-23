"""Fonctions « assistant » du service IA, toutes locales (Ollama) :

- /embed     vecteurs de textes (recherche sémantique dans les incidents)
- /ask       réponse à une question à partir des incidents retrouvés, avec les références citées
- /summary   synthèse HSE mensuelle rédigée à partir des indicateurs du mois
- /handover  résumé structuré d'une passation de poste dictée
"""
from __future__ import annotations

import json
import os
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, Field, field_validator

from report import LLM_KEEP_ALIVE, LLM_TIMEOUT, OLLAMA_URL, LlmClient, LlmUnavailable

EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")


# ---------- vecteurs ----------

class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OllamaEmbedder:
    model = EMBED_MODEL

    def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            r = httpx.post(f"{OLLAMA_URL}/api/embed", json={"model": self.model, "input": texts, "keep_alive": LLM_KEEP_ALIVE}, timeout=LLM_TIMEOUT)
        except httpx.HTTPError as e:
            raise LlmUnavailable(f"Ollama injoignable ({OLLAMA_URL}) : {e}") from e
        if r.status_code == 404:
            raise LlmUnavailable(f"Modèle {self.model} absent : lancez « ollama pull {self.model} »")
        r.raise_for_status()
        return r.json()["embeddings"]


def get_embedder() -> Embedder:
    return OllamaEmbedder()


class EmbedRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=64)


def embed(req: EmbedRequest, embedder: Embedder) -> dict[str, Any]:
    # nomic-embed-text attend un préfixe de tâche ; inoffensif pour les autres modèles.
    vectors = embedder.embed([t.strip()[:4000] or "-" for t in req.texts])
    return {"model": embedder.model, "dimensions": len(vectors[0]) if vectors else 0, "vectors": vectors}


def _ask_llm(llm: LlmClient, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
    raw = llm.chat_json([{"role": "system", "content": system}, {"role": "user", "content": user}], schema)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise LlmUnavailable(f"Réponse du LLM illisible : {e}") from e


def _clean_list(v: Any, n: int = 8) -> list[str]:
    return [str(x).strip() for x in (v or []) if str(x).strip()][:n]


# ---------- questions sur les incidents ----------

class ContextIncident(BaseModel):
    reference: str
    title: str = ""
    date: str = ""
    site: str = ""
    type: str = ""
    severity: str = ""
    status: str = ""
    text: str = ""


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    incidents: list[ContextIncident] = Field(default_factory=list, max_length=20)
    stats: str = Field(default="", max_length=4000)


class AskAnswer(BaseModel):
    answer: str
    sources: list[str] = []

    @field_validator("sources", mode="before")
    @classmethod
    def _sources(cls, v):
        return _clean_list(v, 10)


ASK_SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}},
              "required": ["answer", "sources"]}

ASK_SYSTEM = """Tu es l'assistant HSE de SafeLens pour l'ETAP (pétrole, Tunisie).
Réponds UNIQUEMENT à partir des incidents et des indicateurs fournis. Si l'information n'y est pas, dis-le simplement.
Réponds dans la langue de la question, en 2 à 6 phrases claires, avec des chiffres quand c'est utile.
Dans « sources », mets les références (INC-AAAA-NNNN) des incidents sur lesquels tu t'appuies, et seulement celles-là.
N'invente jamais de référence, de date, de site ni de chiffre."""


def ask(req: AskRequest, llm: LlmClient) -> dict[str, Any]:
    lines = [
        f"- {i.reference} | {i.date} | {i.site} | type {i.type} | gravité {i.severity} | {i.status} | {i.title} : {i.text[:400]}"
        for i in req.incidents
    ]
    user = (f"Question : {req.question}\n\nIndicateurs :\n{req.stats or '(aucun)'}\n\n"
            f"Incidents retrouvés ({len(lines)}) :\n" + ("\n".join(lines) or "(aucun)"))
    a = AskAnswer.model_validate(_ask_llm(llm, ASK_SYSTEM, user, ASK_SCHEMA))
    known = {i.reference for i in req.incidents}
    a.sources = [s for s in a.sources if s in known]  # jamais une référence inventée
    return {"answer": a.answer.strip(), "sources": a.sources}


# ---------- synthèse mensuelle ----------

class SummaryRequest(BaseModel):
    month: str = Field(description="Libellé du mois, ex. « novembre 2026 »")
    stats: dict[str, Any]
    incidents: list[ContextIncident] = Field(default_factory=list, max_length=30)


class MonthlySummary(BaseModel):
    title: str
    overview: str
    highlights: list[str] = []
    recommendations: list[str] = []

    @field_validator("highlights", "recommendations", mode="before")
    @classmethod
    def _lists(cls, v):
        return _clean_list(v, 6)


SUMMARY_SCHEMA = {"type": "object", "properties": {
    "title": {"type": "string"}, "overview": {"type": "string"},
    "highlights": {"type": "array", "items": {"type": "string"}},
    "recommendations": {"type": "array", "items": {"type": "string"}}},
    "required": ["title", "overview", "highlights", "recommendations"]}

SUMMARY_SYSTEM = """Tu rédiges la synthèse HSE mensuelle de l'ETAP, en français, pour la direction.
À partir des indicateurs et des incidents fournis uniquement :
- title : une ligne, le fait marquant du mois ;
- overview : 3 à 5 phrases (volume, gravité, sites, délais de traitement, actions en retard) avec les chiffres fournis ;
- highlights : 3 à 5 faits marquants courts, en citant les références d'incidents si utile ;
- recommendations : 2 à 4 recommandations concrètes tirées des données (sites, types de dangers, retards).
Ne cite aucun chiffre absent des données. Style sobre et professionnel."""


def summary(req: SummaryRequest, llm: LlmClient) -> dict[str, Any]:
    lines = [f"- {i.reference} | {i.date} | {i.site} | {i.type} | {i.severity} | {i.status} | {i.title}" for i in req.incidents]
    user = (f"Mois : {req.month}\n\nIndicateurs (JSON) :\n{json.dumps(req.stats, ensure_ascii=False)[:6000]}\n\n"
            f"Incidents marquants :\n" + ("\n".join(lines) or "(aucun)"))
    return MonthlySummary.model_validate(_ask_llm(llm, SUMMARY_SYSTEM, user, SUMMARY_SCHEMA)).model_dump()


# ---------- passation de poste ----------

class HandoverRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=8000)
    site: str = ""


class HandoverSummary(BaseModel):
    summary: str
    in_progress: list[str] = []
    risks: list[str] = []
    to_do: list[str] = []

    @field_validator("in_progress", "risks", "to_do", mode="before")
    @classmethod
    def _lists(cls, v):
        return _clean_list(v, 8)


HANDOVER_SCHEMA = {"type": "object", "properties": {
    "summary": {"type": "string"},
    "in_progress": {"type": "array", "items": {"type": "string"}},
    "risks": {"type": "array", "items": {"type": "string"}},
    "to_do": {"type": "array", "items": {"type": "string"}}},
    "required": ["summary", "in_progress", "risks", "to_do"]}

HANDOVER_SYSTEM = """Tu résumes une passation de poste dictée par un agent HSE sur un site pétrolier, en français.
- summary : 1 à 2 phrases sur l'état du poste ;
- in_progress : travaux ou interventions en cours ;
- risks : points de vigilance et dangers signalés ;
- to_do : ce que l'équipe suivante doit faire ou vérifier.
Uniquement ce qui est dit dans la note ; listes vides si rien. Phrases courtes."""


def handover(req: HandoverRequest, llm: LlmClient) -> dict[str, Any]:
    user = f"Site : {req.site or 'non précisé'}\n\nNote de passation :\n{req.transcript}"
    return HandoverSummary.model_validate(_ask_llm(llm, HANDOVER_SYSTEM, user, HANDOVER_SCHEMA)).model_dump()
