# Enspd-Documents-Portail-Officiel

Plateforme de demande et de suivi des documents officiels de l'ENSPD
(École Nationale Supérieure Polytechnique de Douala).

## Technologies
Django, SQLite, Bootstrap

## Installation
git clone <adresse du dépôt>
cd Enspd-Documents-Portail-Officiel
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

## Branches
- main : version finale validée
- dev : branche de test

## Configuration

En développement, aucune configuration n'est nécessaire. En production, définir :

| Variable | Rôle |
|---|---|
| `DJANGO_DEBUG` | `0` pour la production (obligatoire) |
| `DJANGO_SECRET_KEY` | Clé secrète, longue et aléatoire (obligatoire) |
| `DJANGO_ALLOWED_HOSTS` | Noms de domaine autorisés, séparés par des virgules (obligatoire) |
| `DJANGO_SITE_URL` | Adresse publique, utilisée dans les e-mails |
| `DJANGO_CSRF_ORIGINS` | Origines de confiance pour les formulaires, ex. `https://portail.exemple.org` |
| `DJANGO_DERRIERE_PROXY` | `1` si un proxy gère le HTTPS |
| `DJANGO_HSTS_SECONDS` | Durée HSTS en secondes (3600 par défaut) |
| `DJANGO_EMAIL_HOST` | Serveur SMTP d'envoi des e-mails (obligatoire en production), ex. `smtp.gmail.com` |
| `DJANGO_EMAIL_USER` | Identifiant du compte d'envoi |
| `DJANGO_EMAIL_PASSWORD` | Mot de passe du compte d'envoi (pour Gmail : un « mot de passe d'application ») |
| `DJANGO_EMAIL_FROM` | Adresse d'expédition affichée, ex. `ENSPD Documents <portail@exemple.org>` |

Vérifications avant chaque commit : `verifier`.