# ENSPD · Portail de demandes de documents officiels

Plateforme web de demande et de suivi des documents officiels de l'École Nationale Supérieure
Polytechnique de Douala (ENSPD) : relevés de notes, certificats de scolarité, attestations,
diplômes, lettres de recommandation, dossiers de mise en stage.

Le portail **ne remplace pas** la procédure officielle (vérification, cachet, signature manuscrite
du directeur). Il supprime les déplacements inutiles et les files d'attente : l'étudiant consulte
ce qui est disponible, dépose sa demande à distance avec ses pièces, suit son avancement, puis se
présente au guichet une fois le document prêt. Le document reste sur papier.

Projet de session en gestion de projet.

## Fonctionnalités

**Étudiants et anciens étudiants**
- Inscription avec matricule et preuve d'inscription, validation automatique par comparaison avec
  les listes officielles ou, à défaut, par un agent
- Connexion en deux étapes : mot de passe puis code à 6 chiffres envoyé par e-mail
- Catalogue des documents (service, délai, pièces à fournir, disponibilité), sans frais
- Demande avec pièces jointes : quitus et reçus de paiement (obligatoire), lettre au directeur
  (facultative), une demande par document et par période
- Suivi des statuts, historique, notifications par e-mail, annulation tant que la demande n'est
  pas prise en charge, dépôt d'une nouvelle pièce si une correction est demandée
- Récépissé PDF avec numéro de suivi et QR code
- Code de retrait à présenter au guichet avec une pièce d'identité
- Annonces officielles avec « J'aime » et copie du lien

**Agents (scolarité, stages, affaires académiques)**
- Validation des inscriptions douteuses (score de correspondance et preuve affichés)
- Tableau de bord par service : compteurs, filtres, recherche, étiquette « En retard » après 7 jours
- Traitement : prise en charge, demande de correction, validation des pièces, mise à disposition,
  rejet motivé
- Retrait au guichet par saisie du code
- Publication d'annonces selon le rôle

**Super admin**
- Gestion des comptes, du catalogue, des listes de référence (import CSV)
- Statistiques : demandes par statut, service et document, délai moyen, retards

**Automatismes**
- Relance par e-mail des étudiants dont la demande n'avance plus depuis 7 jours
- Historique complet de chaque changement de statut (qui, quand, pourquoi)

## Technologies

Python, Django 6.1, SQLite, Bootstrap 5, ReportLab (récépissé PDF). Aucun framework JavaScript.

## Installation

Prérequis : Python 3.12 ou plus récent, Git.

```
git clone https://github.com/NGLITANG-Ruben/Enspd-Documents-Portail-Officiel.git
cd Enspd-Documents-Portail-Officiel
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Sous Linux ou macOS, remplacer `venv\Scripts\activate` par `source venv/bin/activate`.

Ouvrir http://127.0.0.1:8000. L'administration est sur http://127.0.0.1:8000/admin/.
En développement, **les e-mails (dont les codes de connexion) s'affichent dans le terminal** où
tourne `runserver`.

## Données de démonstration

```
python manage.py charger_demo
```
Charge des comptes, des demandes dans tous les états, des annonces et une liste de référence,
tous fictifs. Mot de passe de chaque compte : `Demo-ENSPD-2026!`.

| Rôle | Identifiant |
|---|---|
| Agent scolarité | `agent_scolarite` |
| Agent stages | `agent_stages` |
| Agent affaires académiques | `agent_affaires` |
| Étudiant (demandes variées) | `22G00500`, `23G01234`, `24G00042` |
| Étudiant en attente de validation | `21G00777` |

Le super admin est le compte créé avec `createsuperuser`. Pour tout supprimer :
`python manage.py charger_demo --effacer`. Cette commande refuse de s'exécuter hors développement.

## Matricules

Un matricule ENSPD comporte 8 caractères, par exemple `22G00500` : l'année d'entrée sur deux
chiffres (22 = 2022), la lettre G, puis un numéro de 00001 à 99999. L'écriture est tolérante
(`22g-00500` est accepté).

## Commandes utiles

| Commande | Rôle |
|---|---|
| `verifier` | Contrôle la configuration, les migrations et lance tous les tests |
| `python manage.py test` | Lance les tests seuls |
| `python manage.py envoyer_relances` | Envoie les relances (`--simulation` pour compter sans envoyer) |
| `python manage.py tester_email adresse` | Envoie un message d'essai pour vérifier la messagerie |
| `python manage.py charger_demo` | Charge les données de démonstration |

Pour importer une liste de référence (anciens et nouveaux étudiants) : administration, section
« Références étudiants », bouton « Importer un fichier CSV ». Colonnes : nom, matricule,
promotion, filiere. Un exemple se trouve dans `donnees_test/references_test.csv`.

## Configuration

En développement, aucune configuration n'est nécessaire. Variables d'environnement :

| Variable | Rôle |
|---|---|
| `DJANGO_DEBUG` | `0` pour la production (obligatoire dans ce cas) |
| `DJANGO_SECRET_KEY` | Clé secrète longue et aléatoire (obligatoire en production) |
| `DJANGO_ALLOWED_HOSTS` | Noms de domaine autorisés, séparés par des virgules (obligatoire en production) |
| `DJANGO_SITE_URL` | Adresse publique, utilisée dans les liens des e-mails |
| `DJANGO_CSRF_ORIGINS` | Origines de confiance, ex. `https://portail.exemple.org` |
| `DJANGO_DERRIERE_PROXY` | `1` si un serveur frontal gère le HTTPS |
| `DJANGO_HSTS_SECONDS` | Durée HSTS en secondes (3600 par défaut) |
| `DJANGO_EMAIL_HOST` | Serveur SMTP. Défini : envoi réel, même en développement. Obligatoire en production |
| `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD` | Identifiants du compte d'envoi |
| `DJANGO_EMAIL_FROM` | Adresse d'expédition affichée |

Envoi réel d'e-mails en local (exemple, session de terminal courante uniquement) :
```
set DJANGO_EMAIL_HOST=smtp.gmail.com
set DJANGO_EMAIL_USER=adresse@gmail.com
set DJANGO_EMAIL_PASSWORD=mot-de-passe-d-application
set DJANGO_EMAIL_FROM=ENSPD Documents <adresse@gmail.com>
python manage.py tester_email destinataire@exemple.org
```
Ne jamais écrire ces valeurs dans un fichier du dépôt.

## Organisation du code

| Application | Contenu |
|---|---|
| `comptes` | Utilisateurs, rôles, inscription, codes OTP, limitation des tentatives |
| `verification` | Listes de référence, import CSV, moteur de rapprochement des inscriptions |
| `catalogue` | Types de documents |
| `demandes` | Demandes, pièces jointes, statuts, historique, notifications, relances, récépissé, statistiques |
| `annonces` | Annonces, « J'aime », partage |

Patterns utilisés : MVT et Active Record (Django), State (table des transitions de statut),
Strategy (canal d'envoi du code), Observer simplifié (fonction unique `changer_statut`),
Decorator (accès par rôle).

## Qualité et sécurité

- Plus de 300 tests automatiques : règles métier, droits par rôle, parcours complets, sécurité
- `verifier` en local et GitHub Actions à chaque envoi : une fusion n'est faite que sur coche verte
- Mots de passe hachés, codes OTP hachés et limités en essais, blocage après échecs répétés,
  protection CSRF, fichiers déposés dans un dossier privé jamais servi directement
- Un test lance le contrôle de déploiement de Django avec des réglages de production

## Flux de travail Git

- `main` : version livrée et validée
- `dev` : intégration et tests
- `feature/...` : une branche par fonctionnalité, fusionnée dans `dev` par Pull Request

## Documentation

- `docs/conception.md` : conception (cas d'utilisation, données, états, séquences, règles)
- `docs/recette.md` : scénarios de recette à dérouler à la main

## Limites connues

- Pas de réinitialisation du mot de passe en libre-service (le super admin le fait depuis
  l'administration)
- Pas de code OTP pour l'administration Django (`/admin/`)
- Pas de commentaires sur les annonces, pas de SMS ou WhatsApp, pas de paiement en ligne
- Feuilles de style Bootstrap chargées depuis un réseau de diffusion externe
- Pas d'analyse antivirus des fichiers déposés

## Auteur

NGLITANG Ruben,
ATANGANA AYISSI NESTOR,
DJON LEATICIA,
ENSPD. Projet académique.
