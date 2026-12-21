"""Rapport structuré par un LLM local (Ollama) à partir de la transcription et des détections.

Le LLM propose ; l'inspecteur valide. Sortie JSON imposée par schéma, température basse,
et validation Pydantic : une réponse hors schéma est refusée (une seule nouvelle tentative).
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, Literal, Protocol

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

log = logging.getLogger("safelens.ai.report")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:3b")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "180"))

MISSING_FIELDS = ("type", "place", "severity", "description")

IncidentType = Literal["ppe", "fire", "smoke", "leak", "spill", "fall", "electrical", "near_miss", "other"]


class DetectionIn(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1)


class ReportRequest(BaseModel):
    transcript: str = Field(default="", max_length=5000)
    detections: list[DetectionIn] = Field(default_factory=list, max_length=200)
    title: str | None = Field(default=None, max_length=150)
    place: str | None = Field(default=None, max_length=200)
    type_hint: str | None = None
    language: Literal["fr", "ar", "en"] = "fr"


class ReportProposal(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    description: str = Field(min_length=1, max_length=2000)
    type: IncidentType
    probability: int = Field(ge=1, le=5, description="1 = rare … 5 = presque certain")
    consequence: int = Field(ge=1, le=5, description="1 = négligeable … 5 = catastrophique")
    severity: Literal["low", "medium", "high", "critical"] | None = Field(
        default=None, description="Gravité globale estimée directement avec la grille HSE")
    risk_justification: str = Field(default="", max_length=300, description="Une phrase : pourquoi ces deux notes")
    place: str = Field(default="", max_length=200, description="Lieu cité dans la note (zone, unité, équipement, site), sinon vide")
    missing: list[str] = Field(default_factory=list, max_length=5, description="Champs que la note ne permet pas de remplir")
    hazards: list[str] = Field(default_factory=list, max_length=8)
    actions: list[str] = Field(default_factory=list, max_length=5)
    questions: list[str] = Field(default_factory=list, max_length=3)

    @field_validator("missing")
    @classmethod
    def known_fields(cls, v: list[str]) -> list[str]:
        return [f for f in dict.fromkeys(x.strip().lower() for x in v) if f in MISSING_FIELDS]

    @field_validator("hazards", "actions", "questions")
    @classmethod
    def strip_empty(cls, v: list[str]) -> list[str]:
        return [s.strip() for s in v if s and s.strip()]


SYSTEM_PROMPT = """Tu es l'assistant HSE de SafeLens sur des sites pétroliers d'ETAP (Tunisie).
À partir de la note vocale transcrite d'un inspecteur et des objets détectés sur ses photos,
rédige un rapport d'incident court, factuel et professionnel.

Règles :
- N'invente aucun fait : utilise seulement la transcription et les détections. Pas de nom de personne.
- La transcription peut mélanger derja tunisienne, français et anglais : comprends-la, mais réponds en {lang}.
- title : 5 à 12 mots, précis (quoi + où si connu).
- description : 2 à 4 phrases ; ce qui a été observé, où, le risque.
- type : une valeur parmi ppe, fire, smoke, leak, spill, fall, electrical, near_miss, other
  (other si la note ne permet pas de savoir).
- place : tout lieu mentionné dans la note, même vague ou mal prononcé : nom de site ou de champ
  (El Borma, Ashtart, Miskar…), zone, unité, équipement (derrick 2, bac 3, pompe P-101, salle de contrôle,
  pipeline, quai, atelier). Recopie-le en quelques mots, en corrigeant l'orthographe évidente.
  Chaîne vide seulement si la note ne mentionne aucun lieu. N'invente jamais de lieu.
- missing : les champs que la note et les photos ne permettent PAS de remplir, parmi type, place, description.
  Liste vide si tout est clair. Ne mets jamais severity : la gravité s'estime toujours avec probability et consequence.
- probability (1-5) : 1 rare ; 2 peu probable ; 3 possible (danger présent mais maîtrisé) ;
  4 probable (danger actif, personnes exposées) ; 5 presque certain (accident en cours ou imminent).
- consequence (1-5) : 1 négligeable (aucune blessure) ; 2 mineure (premiers soins, petite fuite contenue) ;
  3 modérée (arrêt de travail, fuite non contenue) ; 4 grave (blessure grave, départ de feu, pollution) ;
  5 catastrophique (décès, explosion, incendie majeur). Feu ou fumée près d'hydrocarbures → au moins 4.
- Ne donne 5 que si la transcription ou les détections le montrent clairement. En cas de doute, prends la note
  la plus basse : l'inspecteur peut la relever.
- severity : la gravité globale, en appliquant cette grille (la pire issue réaliste si rien ne change) :
  low = aucune blessure possible à court terme, écart d'organisation ou de rangement, petite fuite déjà contenue,
        EPI absent hors de toute tâche dangereuse ;
  medium = blessure légère possible (premiers soins), petit rejet contenu sur site, EPI manquant pendant une tâche
        courante, presque-accident à faible énergie ;
  high = blessure grave réaliste ou rejet non contenu : EPI manquant pendant levage, travail en hauteur ou travaux
        à chaud, travail en hauteur sans protection, pièces sous tension accessibles, départ de feu ou fumée maîtrisés,
        blessure avec arrêt ;
  critical = mort, explosion ou incendie majeur possibles maintenant : gaz ou H2S libéré, source d'ignition près
        d'hydrocarbures, grand déversement qui atteint le sol naturel ou la mer, blessé grave, feu non maîtrisé.
  probability et consequence doivent être cohérentes avec cette gravité.
- risk_justification : une phrase qui justifie les deux notes par des faits observés.
- hazards : dangers concrets observés. actions : 1 à 3 actions correctives immédiates.
- questions : seulement si une information importante manque (lieu exact, blessés, état actuel) ; sinon liste vide.
Réponds uniquement avec le JSON demandé."""

LANG_NAMES = {"fr": "français", "ar": "arabe", "en": "anglais"}


def build_messages(req: ReportRequest) -> list[dict[str, str]]:
    counts: dict[str, list[float]] = {}
    for d in req.detections:
        counts.setdefault(d.label, []).append(d.confidence)
    det_txt = ", ".join(f"{k} ×{len(v)} (confiance max {max(v):.2f})" for k, v in counts.items()) or "aucune détection"
    user = (
        f"Transcription de la note vocale : « {req.transcript.strip() or '(aucune note vocale)'} »\n"
        f"Objets détectés sur les photos : {det_txt}\n"
        f"Titre saisi par l'inspecteur : {req.title or '(aucun)'}\n"
        f"Lieu saisi : {req.place or '(non précisé)'}\n"
        f"Type choisi par l'inspecteur : {req.type_hint or '(non choisi)'}"
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT.format(lang=LANG_NAMES[req.language])},
        {"role": "user", "content": user},
    ]


class LlmUnavailable(RuntimeError):
    pass


class LlmClient(Protocol):
    def chat_json(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> str: ...


class OllamaClient:
    def chat_json(self, messages: list[dict[str, str]], schema: dict[str, Any]) -> str:
        try:
            r = httpx.post(
                f"{OLLAMA_URL}/api/chat",
                json={"model": LLM_MODEL, "messages": messages, "format": schema, "stream": False,
                      "options": {"temperature": 0.1, "num_ctx": 4096}},
                timeout=LLM_TIMEOUT,
            )
        except httpx.HTTPError as e:
            raise LlmUnavailable(f"Ollama injoignable ({OLLAMA_URL}) : {e}") from e
        if r.status_code == 404:
            raise LlmUnavailable(f"Modèle {LLM_MODEL} absent : lancez « ollama pull {LLM_MODEL} »")
        r.raise_for_status()
        return r.json()["message"]["content"]


def get_llm() -> LlmClient:
    return OllamaClient()


PLACE_WORDS = (
    # français
    r"derrick|bac|pompe|puits|forage|zone|unit[ée]|salle de contr[ôo]le|salle|local|quai|pipeline|ligne|plate-?forme|champ"
    r"|terminal|atelier|r[ée]servoir|compresseur|s[ée]parateur|torch[eè]re?|vanne|station|d[ée]p[ôo]t|parc|citerne|manifold"
    r"|[ée]chafaudage|rack|groupe [ée]lectrog[èe]ne|g[ée]n[ée]rateur|escalier|armoire|bureau|cl[ôo]ture|cuisine|magasin"
    r"|entrep[ôo]t|poste|laboratoire|base de vie|parking|portail|chaudi[èe]re|four|colonne|ballon|[ée]changeur|plancher"
    # anglais
    r"|tank|pump|well|platform|area|room|house|floor|gate|warehouse|kitchen|camp|yard|deck|rig|flare|separator"
    r"|compressor|generator|office|line"
    # arabe et derja
    r"|منطقة|مضخة|المضخة|خزان|الخزان|غرفة|محطة|مولد|المولد|الشعلة|بئر|البئر|الحفر|الورشة|المخزن|المكتب|الرصيف|الأنبوب|الصمام"
    r"|البارك|البومبة|اللوكال|الجينيراتور|التورشار|الشانطي|الديبو|الماڨازان|المڨازة")
STOP = r"et|avec|où|qui|il|elle|ils|on|mais|car|donc|pendant|pour|sans|and|with|without|during|while|near|و|أثناء|وقت|بلا|بدون"
PLACE_RE = re.compile(
    rf"\b(?:{PLACE_WORDS})\b(?:(?!\s(?:{STOP})\s)[^,.;:!?،\n]){{0,40}}",
    re.IGNORECASE)
TAG_RE = re.compile(r"\b[A-Z]{1,4}-\d{1,4}\b")  # repère d'équipement : P-102, V-12, SK-4


def find_place(transcript: str) -> str:
    """Lieu repris tel quel de la note quand le LLM l'a laissé vide (« derrick 2 au champ d'El Borma »)."""
    found: list[str] = []
    for m in PLACE_RE.finditer(transcript or ""):
        words = m.group(0).split()[:7]
        text = " ".join(words).strip(" -")
        if text and not any(text.lower() in f.lower() for f in found):
            found.append(text)
        if len(found) == 2:
            break
    if not found:
        found = list(dict.fromkeys(TAG_RE.findall(transcript or "")))[:2]
    return ", ".join(found)[:200]


SEVERITIES = ["low", "medium", "high", "critical"]
DIRECT_SEVERITY = os.environ.get("REPORT_DIRECT_SEVERITY", "1") != "0"


def matrix_severity(p: int, c: int) -> str:
    s = p * c
    return "critical" if s >= 15 else "high" if s >= 10 else "medium" if s >= 5 else "low"


def align_risk(p: int, c: int, severity: str) -> tuple[int, int]:
    """Note probabilité × conséquence la plus proche de celle du modèle qui tombe dans la gravité qu'il a estimée.

    Le petit modèle juge mieux la gravité d'ensemble que deux notes séparées dont le produit amplifie les écarts ;
    on garde ses deux notes autant que possible pour que la matrice reste lisible par l'inspecteur."""
    if matrix_severity(p, c) == severity:
        return p, c
    best = min(((abs(pp - p) + abs(cc - c), -cc, pp, cc) for pp in range(1, 6) for cc in range(1, 6)
                if matrix_severity(pp, cc) == severity))
    return best[2], best[3]


def generate(req: ReportRequest, llm: LlmClient) -> dict[str, Any]:
    schema = ReportProposal.model_json_schema()
    messages = build_messages(req)
    t = time.time()
    last_error = None
    for attempt in (1, 2):
        raw = llm.chat_json(messages, schema)
        try:
            proposal = ReportProposal.model_validate(json.loads(raw))
            if not req.transcript.strip() and not req.detections:
                # Rien d'observé : pas de note de risque inventée, on demande des précisions.
                proposal.probability = proposal.consequence = 1
                proposal.risk_justification = "Aucune observation (ni note vocale ni objet détecté) : risque à préciser."
                proposal.missing.append("severity")
            elif DIRECT_SEVERITY and proposal.severity in SEVERITIES:
                proposal.probability, proposal.consequence = align_risk(
                    proposal.probability, proposal.consequence, proposal.severity)
            # Ce que l'inspecteur devra compléter à la main, sans dépendre de l'humeur du LLM.
            proposal.place = proposal.place.strip() or find_place(req.transcript)
            if not proposal.place and not (req.place or "").strip():
                proposal.missing.append("place")
            if proposal.type == "other":
                proposal.missing.append("type")
            # Un champ rempli n'est pas « à compléter », quoi qu'en dise le LLM.
            filled = {"place": bool(proposal.place), "type": proposal.type != "other",
                      "description": bool(proposal.description.strip())}
            proposal.missing = [f for f in proposal.missing if not filled.get(f, False)]
            if req.transcript.strip() or req.detections:
                # Gravité toujours estimée dès qu'il y a une observation (matrice de risque).
                proposal.missing = [f for f in proposal.missing if f != "severity"]
            proposal.missing = [f for f in dict.fromkeys(proposal.missing) if f in MISSING_FIELDS]
            return {"proposal": proposal.model_dump(), "model": LLM_MODEL, "attempts": attempt,
                    "processing_seconds": round(time.time() - t, 2)}
        except (json.JSONDecodeError, ValidationError) as e:
            last_error = e
            log.warning("Réponse LLM hors schéma (essai %d) : %s", attempt, str(e)[:200])
            messages = messages + [{"role": "assistant", "content": raw},
                                   {"role": "user", "content": "Le JSON ne respecte pas le schéma. Renvoie un JSON valide."}]
    raise ValueError(f"Réponse du LLM invalide après 2 essais : {str(last_error)[:300]}")
