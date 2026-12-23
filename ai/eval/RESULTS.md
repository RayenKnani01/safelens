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
