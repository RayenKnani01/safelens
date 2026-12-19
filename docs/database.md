# Modèle de données (Sprint 0)

| Table | Rôle |
| --- | --- |
| users | utilisateurs, rôle (inspector, supervisor, hse_manager, admin, viewer), site |
| sites / zones / equipment | référentiel des sites, zones et équipements |
| incidents | incident : titre, gravité, statut, GPS, déclarant, site, équipement |
| media | photos, vidéos, audio (chemin MinIO, transcription, détections IA) |
| ai_results | sortie brute de l'IA pour traçabilité |
| workflow_steps | historique des changements de statut |
| corrective_actions | actions correctives : responsable, échéance, statut, preuve |
| notifications | notifications push / e-mail / SMS |

Cycle de vie : draft → submitted → (returned) → approved → actions_in_progress → verification → closed.
Source : `backend/app/models/__init__.py`.
