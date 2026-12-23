# Mesurer la transcription du derja

1. Relisez les phrases `d01.txt` … `d25.txt` et corrigez les mots qui ne se disent pas ainsi.
2. Enregistrez chaque phrase sur un téléphone, par plusieurs personnes, si possible avec un peu de bruit.
3. Nommez l'audio comme le texte (`d01.m4a`, `d02.m4a`…) et posez-le dans ce dossier (l'audio n'est pas envoyé sur GitHub).
4. Service IA lancé : `python ai/eval/eval_wer.py --dir ai/eval/notes_derja --lang ar`

Objectif du cahier des charges : WER ≤ 30 %. Résultat dans `ai/eval/results/wer_perso.json`.
