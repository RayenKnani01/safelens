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

# Fuites et déversements : modèle v3 (28/12/2026)

v2 n'avait aucune photo de fuite à l'entraînement et n'en voyait aucune. v3 en a 1 363 (1 199 scènes différentes), plus 293 photos
sans fuite du même genre. RTX 3050, YOLO11n, 40 époques.

**Seuil.** Choisi sur la validation (148 photos de fuites) : le plus bas qui garde moins de 2 % de fausses alertes, soit 0,15.
Mesuré ensuite sur le test (231 photos de fuites, 1 103 sans), séparé de l'entraînement par scène (`build_leaks.py`) :

| Seuil | Fuites signalées | dont boîte sur la fuite | Fausses alertes |
| --- | --- | --- | --- |
| **0,15 (retenu)** | **80 %** | **74 %** | **2,6 %** |
| 0,25 | 64 % | 60 % | 1,0 % |
| 0,35 (autres classes) | 45 % | 42 % | 0,5 % |

**Photos du projet**, jamais vues à l'entraînement ni pour le choix du seuil (`leak_photos.json`) :

| | v2 | v3 à 0,15 |
| --- | --- | --- |
| Photos de fuites signalées | 0 sur 9 | 6 sur 9 |
| dont boîte sur la fuite | 0 | 5 |
| Fausses alertes sur les photos sans fuite | 0 sur 47 | 3 sur 47 |

- `oil_1.jpg` a été mise de côté avant tout résultat : on y voit des équipes de nettoyage, mais pas d'huile. En la comptant : 6 sur 10.
- `01_deversement_huile_ouvriers.jpg` est signalée, mais la boîte entoure un creux entre des rochers et non l'huile.
- Manquées : `insp_02_futs_qui_fuient` (nuit, produit clair, 0,145), `02_sol_contamine_EPI` et `oil_5` (sol entièrement souillé, vu de près).
- Fausses alertes : des arbres sombres sous la torchère, une bride rouillée, un soudeur.

**Autres classes**, sur le jeu de test de v2 : mAP@0.5 moyen 0,833 → 0,835. Part des photos signalées au seuil 0,35 :

| Classe | Photos | v2 | v3 |
| --- | --- | --- | --- |
| Feu | 428 | 90,7 % | 90,4 % |
| Fumée | 250 | 98,4 % | 97,6 % |
| Sans casque | 108 | 88,0 % | 88,9 % |
| Sans gilet | 32 | 71,9 % | 75,0 % |

Limites : les photos de fuites viennent surtout d'usines, de sols et de postes électriques ; 26 seulement montrent du brut sur un champ
pétrolier. Des photos des sites d'ETAP seraient le meilleur moyen d'aller plus loin. Une fuite de gaz ne se voit pas : le modèle ne la détecte pas.
