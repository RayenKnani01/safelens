# DerrickSafe · Alertes

Page que l'on ajoute à l'écran d'accueil de l'iPhone pour recevoir les alertes de DerrickSafe quand l'application est fermée.

- Web Push standard : gratuit, sans compte de développeur Apple, sans autre application.
- La page ne parle à aucun serveur. L'abonnement du téléphone va à l'application DerrickSafe (`safelens://push`), qui le donne au serveur du site.
- Les alertes ne portent ni nom, ni lieu, ni numéro. Elles sont chiffrées pour le seul téléphone visé.
- `?k=` clé publique du serveur, `?l=` langue (fr, ar, en), `#o=emergency|drill|alerts&d=` alerte touchée.

Changer un fichier : augmenter `CACHE` dans `sw.js`.
