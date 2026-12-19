# SafeLens Mobile (Flutter)

## Créer le projet (une seule fois)
```bash
cd mobile
flutter create --org tn.etap --project-name safelens_mobile --platforms android .
```
Puis remplacer `lib/` par le dossier `lib/` fourni ici et ajouter les dépendances :
```bash
flutter pub add dio flutter_riverpod go_router sqflite path_provider camera record geolocator \
  connectivity_plus flutter_secure_storage firebase_messaging tflite_flutter uuid intl
flutter run
```

## Organisation (par fonctionnalité)
```
lib/
  main.dart                 point d'entrée
  core/theme.dart           couleurs et typographie SafeLens
  core/api_client.dart      client HTTP vers l'API
  features/auth/            connexion
  features/incidents/       capture, voix, rapport (Sprints 3-4)
```
L'émulateur Android joint l'API sur `http://10.0.2.2:8000`.
