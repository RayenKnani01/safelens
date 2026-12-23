# Essais sur la gravité du rapport IA (22/12/2026)

Jeu inédit `report_cases_holdout.json` (20 notes écrites avant les essais), RTX 3050 4 Go.

| Modèle | Méthode | Type | Gravité exacte | Gravité ±1 | Lieu | Score | s / rapport |
| --- | --- | --- | --- | --- | --- | --- | --- |
| qwen2.5:3b | consigne actuelle (en production) | 60 % | 45 % | 85 % | 90 % | 65 % | 6,6 |
| qwen2.5:3b | probabilité × conséquence + grille dans la consigne | 75 % | 40 % | 85 % | 90 % | 68 % | 7,5 |
| qwen2.5:3b | gravité directe, matrice alignée | 75 % | 30 % | 65 % | 90 % | 65 % | 6,7 |
| qwen2.5:7b | probabilité × conséquence + grille | 60 % | 30 % | 90 % | 90 % | 60 % | 24,5 |
| qwen2.5:7b | gravité directe, matrice alignée | 60 % | 25 % | 85 % | 90 % | 58 % | 22,8 |

Conclusion : toutes les variantes restent entre 58 et 68 %, des écarts que 20 notes ne permettent pas de départager ;
aucune n'approche 85 %, donc la consigne actuelle est gardée ; le 7b, qui déborde de la mémoire
du GPU, est 3 à 4 fois plus lent et moins bon. La gravité reste une proposition que l'inspecteur valide.

# Type d'incident : définitions dans la consigne (23/12/2026)

La consigne listait les types sans les définir : « sans casque sous la passerelle » devenait une chute.
Chaque type a maintenant une définition courte, et une règle garde « EPI manquant » quand la note le dit
et ne raconte pas d'accident (`settle_type` dans `ai/service/report.py`). qwen2.5:3b, RTX 3050 4 Go.

| Jeu | Notes | Type avant | Type après | Gravité exacte avant → après | Lieu |
| --- | --- | --- | --- | --- | --- |
| `report_cases.json` (connu, donc optimiste) | 40 | 80 % | 95 % | 40 → 35 % | 100 % |
| `report_cases_holdout.json` | 20 | 60 % | 60 % | 45 → 50 % | 90 % |
| `report_cases_type.json` (écrit avant la correction) | 20 | 70 % | 90 % | 35 → 35 % | 85 % |
| **Ensemble** | **80** | **72,5 %** | **85 %** | 40 → 39 % | 94 % |

Score des trois champs sur les 80 notes : 69 % → 72,5 % (objectif 85 %). La gravité reste le point faible.
Les erreurs de type restantes : presque-accident pris pour une chute, fuite et déversement confondus.
