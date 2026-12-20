# Sprint 0 — Mise en place (semaines 1-2)

Objectif : un dépôt propre où tout démarre avec une commande.

## Checklist
- [ ] Créer le dépôt GitHub `safelens` (privé) et pousser ce squelette sur `main`
- [ ] Créer la branche `dev` et protéger `main` (pull request obligatoire)
- [ ] Créer le tableau GitHub Projects : colonnes À faire / En cours / En revue / Terminé
- [ ] `cp .env.example .env` puis `docker compose up -d` : vérifier http://localhost:8000/health
- [ ] Lancer le web : `cd web && npm install && npm run dev`
- [ ] Créer le projet Flutter (voir `mobile/README.md`) et lancer l'écran de connexion sur l'émulateur
- [ ] Télécharger le modèle LLM : `docker compose exec ollama ollama pull qwen2.5:3b`
- [ ] Vérifier que la CI GitHub Actions passe au vert
- [ ] Diagrammes UML : cas d'utilisation, classes (voir `safelens-backend/src/**/*.schema.ts`), déploiement
- [ ] Revue de sprint avec l'encadrant ETAP

## Définition de « terminé »
Fonctionne de bout en bout, testé, fusionné dans `dev`, documenté.
