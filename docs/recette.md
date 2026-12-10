# Scénarios de recette

Ces scénarios se déroulent **à la main**, dans un navigateur, quand le projet est terminé. Les
règles métier sont déjà couvertes par les tests automatiques ; la recette vérifie ce qu'un
utilisateur voit et fait réellement.

## Préparation

```
python manage.py migrate
python manage.py createsuperuser
python manage.py charger_demo
python manage.py runserver
```

- Adresse : http://127.0.0.1:8000
- **Les e-mails s'affichent dans le terminal** où tourne `runserver` : c'est là qu'on lit les
  codes de connexion à 6 chiffres.
- Mot de passe de tous les comptes de démonstration : `Demo-ENSPD-2026!`
- Comptes : `agent_scolarite`, `agent_stages`, `agent_affaires`, étudiants `22G00500` (Jean Mballa),
  `23G01234` (Marie Ngo), `24G00042` (Paul Tchoua), `21G00777` (Claire Etoundi, en attente de
  validation). Super admin : le compte créé avec `createsuperuser`.
- Se connecter : identifiant et mot de passe, puis le code lu dans le terminal.
- Avoir sous la main deux petits fichiers : un vrai PDF (ou une image JPG/PNG) et un fichier
  `.docx`.

Cocher chaque scénario une fois le résultat attendu constaté. En cas d'écart, noter la page, les
étapes et ce qui s'est affiché.

---

## A. Comptes et accès

### S1 · Inscription avec validation automatique
1. Page d'accueil, bouton « Inscription ».
2. Nom `Nglitang`, prénom `Ruben`, votre adresse e-mail, matricule `19g-00078`, promotion `2019`,
   preuve : le PDF, mot de passe de 8 caractères ou plus (non banal), confirmé.
3. « Créer mon compte », lire le code dans le terminal, le saisir, « Valider ».

**Attendu** : arrivée sur l'espace, message « Votre compte a été validé automatiquement. », bandeau
vert « Votre compte est validé », boutons « Nouvelle demande » et « Mes demandes ».

- [ ] Conforme

### S2 · Inscription contrôlée par un agent
1. Nouvelle inscription : nom `Inconnu`, prénom `Test`, matricule `20G00999` (absent des listes),
   promotion `2020`, autre adresse e-mail, preuve : le PDF.
2. Saisir le code.

**Attendu** : message « Votre compte sera contrôlé par un agent de la scolarité. », bandeau jaune
« en attente de validation », aucun bouton « Nouvelle demande ». Taper à la main
`/demandes/nouvelle/` : retour à l'espace avec un avertissement.

- [ ] Conforme

### S3 · Contrôles de l'inscription
Sur la page d'inscription, tenter successivement : matricule `19C078`, puis `19G0078`, puis
`19G00000` ; mot de passe `12345678` ; preuve `.docx` ; un fichier texte renommé en `.pdf` ;
deux mots de passe différents ; un matricule ou une adresse déjà utilisés.

**Attendu** : chaque tentative est refusée avec un message clair près du champ concerné (le
matricule affiche l'exemple `22G00500`) et aucun compte n'est créé.

- [ ] Conforme

### S4 · Validation d'une inscription par l'agent
1. Se connecter avec `agent_scolarite`, bouton « Inscriptions à valider ».
2. Deux dossiers : Claire Etoundi (matricule connu, « Nom proche mais pas identique », environ
   82 %) et celui de S2 (« Matricule introuvable »).
3. « Voir la preuve » ouvre le PDF. Valider Claire, refuser le compte de S2.
4. Se connecter avec `21G00777`, puis avec le compte refusé.

**Attendu** : Claire accède à « Nouvelle demande ». Le compte refusé voit « Votre inscription n'a
pas pu être validée ».

- [ ] Conforme

### S5 · Code de connexion et erreurs
1. Se connecter avec `22G00500` : saisir un mauvais code.
2. Recommencer jusqu'à 5 mauvais codes, puis saisir le bon.
3. Cliquer « Renvoyer un code », immédiatement puis après une minute.

**Attendu** : « Code incorrect. » à chaque erreur ; après 5 erreurs, même le bon code est refusé
(« Demandez un nouveau code ») ; le renvoi immédiat répond « Patientez une minute » ; après une
minute un nouveau code arrive dans le terminal et l'ancien ne fonctionne plus.

- [ ] Conforme

### S6 · Blocage après échecs de mot de passe
1. Page « Connexion » : 5 fois le matricule `23G01234` avec un mauvais mot de passe.
2. Une sixième fois avec le **bon** mot de passe.

**Attendu** : le message « Identifiant ou mot de passe incorrect. » est le même quel que soit le
cas ; la sixième tentative affiche « Trop de tentatives. Réessayez dans 15 minute(s). ». Pour
débloquer : administration, « Limites de tentatives », supprimer la ligne.

- [ ] Conforme

### S7 · Accès réservés aux bons rôles
1. Non connecté : ouvrir `/demandes/` (renvoi vers la connexion).
2. Connecté en étudiant : ouvrir `/verification/inscriptions/`, `/demandes/traitement/` et
   `/demandes/statistiques/`.
3. Connecté avec `agent_stages` : ouvrir « Demandes à traiter ».
4. Connecté avec `agent_scolarite` : « Nouvelle annonce », regarder les catégories proposées.
5. « Se déconnecter ».

**Attendu** : étape 2, page « 403 Forbidden » trois fois ; étape 3, seules les demandes du service
des stages ; étape 4, uniquement « Retrait et signature » ; étape 5, retour à l'accueil.

- [ ] Conforme

---

## B. Catalogue et demandes

### S8 · Catalogue et disponibilité
1. Connecté en étudiant : bouton « Catalogue ».
2. Super admin, administration, « Types de documents » : décocher « Disponible » pour « Relevé de
   notes », enregistrer.
3. Revenir au catalogue puis à « Nouvelle demande ».

**Attendu** : neuf documents avec service, périodicité, délai et pièces ; le relevé affiche
« Indisponible » et n'est plus proposé dans le formulaire. Recocher ensuite la case.

- [ ] Conforme

### S9 · Faire une demande et obtenir le récépissé
1. Étudiant `22G00500`, « Nouvelle demande » : « Relevé de notes », année `2026-2027`, semestre 2,
   un motif, quitus : le PDF. « Envoyer la demande ».
2. Sur la page de la demande, « Télécharger le récépissé (PDF) ».
3. Essayer ensuite : sans quitus ; le même document, la même année et le même semestre ; sans
   semestre ; un `.docx`.

**Attendu** : message « Demande ENS-… envoyée », statut « Soumise », historique, e-mail « Demande
reçue » dans le terminal. Le PDF montre le numéro de suivi, un QR code et les pièces, **sans code
de retrait**. Les quatre essais sont refusés avec un message.

- [ ] Conforme

### S10 · Annulation
1. Sur la demande de S9 (« Soumise »), « Annuler la demande », confirmer.
2. Refaire la même demande.
3. En agent, prendre cette seconde demande en charge, puis revenir en étudiant.

**Attendu** : statut « Annulée » et e-mail ; la nouvelle demande est acceptée ; une fois prise en
charge, le bouton d'annulation a disparu.

- [ ] Conforme

### S11 · Traitement jusqu'à la mise à disposition
1. Agent `agent_scolarite`, « Demandes à traiter », ouvrir la demande de S10.
2. « Prendre en charge », ouvrir le quitus, « Valider les pièces ».
3. Lieu `Porte 12`, « Document signé : mettre à disposition ».
4. Se connecter en étudiant `22G00500` et ouvrir la demande.

**Attendu** : un e-mail à chaque étape dans le terminal ; statut « Prête à retirer » ; l'étudiant
voit le lieu et un **code de retrait de 8 caractères** ; l'agent ne voit jamais ce code.

- [ ] Conforme

### S12 · Correction de pièces
1. Agent : prendre en charge une demande « Soumise », puis « Demander une correction » sans
   commentaire, puis avec `Quitus illisible`.
2. Étudiant : ouvrir la demande, « Déposer une nouvelle pièce », envoyer le PDF.

**Attendu** : sans commentaire, message d'obligation ; avec commentaire, statut « Pièces à
corriger » et e-mail reprenant la précision ; après dépôt, retour à « En vérification ».

- [ ] Conforme

### S13 · Rejet motivé
1. Agent : une demande « En vérification », « Rejeter » sans motif, puis avec `Document introuvable`.
2. Étudiant : ouvrir la demande.

**Attendu** : motif obligatoire ; statut « Rejetée » avec le motif affiché ; plus aucune action
possible ; e-mail de rejet.

- [ ] Conforme

### S14 · Retrait au guichet
1. Agent `agent_scolarite`, « Retrait au guichet ».
2. Saisir le code de la demande prête (affiché au chargement de la démonstration, ou sur la page de
   l'étudiant) en minuscules avec un tiret au milieu, « Rechercher ».
3. Vérifier le nom et le matricule, « Confirmer la remise du document ».
4. Ressaisir le même code. Puis saisir plusieurs codes faux d'affilée (une dizaine).

**Attendu** : l'identité de l'étudiant s'affiche ; après confirmation, statut « Retirée » et e-mail ;
le même code répond « Code inconnu… » ; après une dizaine d'essais faux, « Trop de codes
incorrects » même avec un bon code (blocage 10 minutes).

- [ ] Conforme

### S15 · Tableau de bord de l'agent
1. `agent_stages`, « Demandes à traiter ».
2. Observer les compteurs ; filtrer par statut, par « En retard » ; rechercher `Ngo`, puis un
   numéro de suivi.

**Attendu** : la lettre de recommandation de Marie Ngo (10 jours sans réponse) porte l'étiquette
« En retard » ; filtres et recherche cohérents ; un agent ne voit pas les demandes de l'autre
service.

- [ ] Conforme

---

## C. Annonces

### S16 · Annonces, J'aime et partage
1. `agent_affaires`, « Annonces » puis « Nouvelle annonce » : catégorie « Résultats de concours »,
   titre, texte contenant `<b>gras</b>`, cocher l'épinglage, « Publier ».
2. Étudiant : « Mes demandes » (bandeau), puis « Annonces ».
3. « J'aime », puis « Je n'aime plus » ; « Copier le lien », coller dans la barre d'adresse.
4. `agent_affaires` : « Archiver » l'annonce, puis « Voir les archives ».
5. `agent_scolarite` : ouvrir une annonce officielle.

**Attendu** : le texte `<b>gras</b>` s'affiche tel quel ; le bandeau montre l'annonce épinglée ; le
compteur de « J'aime » suit chaque clic ; le compteur de copies augmente une seule fois par
session ; le lien ouvre l'annonce ; l'annonce archivée disparaît de la liste, perd son épinglage
et apparaît dans les archives ; l'agent de scolarité n'a ni « Modifier » ni « Archiver » sur une
annonce officielle.

- [ ] Conforme

---

## D. Automatismes et pilotage

### S17 · Relances
Dans un second terminal (environnement virtuel activé) :
```
python manage.py envoyer_relances --simulation
python manage.py envoyer_relances
python manage.py envoyer_relances
```
**Attendu** : « Simulation : 1 relance(s) seraient envoyée(s). », puis « 1 relance(s) envoyée(s),
0 échec(s). » avec un e-mail « Votre demande attend toujours une réponse » dans le terminal du
serveur, puis « 0 relance(s) envoyée(s) ». La relance est retentée après un nouveau changement de
statut suivi de 7 jours : cas couvert par les tests automatiques.

- [ ] Conforme

### S18 · Statistiques
Super admin, bouton « Statistiques ».

**Attendu** : totaux, demandes par statut, par service et par document, comptes à valider, délai
moyen jusqu'à la mise à disposition, cohérents avec ce qui a été fait pendant la recette.

- [ ] Conforme

### S19 · Administration
1. Super admin, « Utilisateurs » : changer le rôle d'un compte de test.
2. « Types de documents » : modifier un délai directement dans la liste.
3. « Références étudiants », « Importer un fichier CSV » : source `Essai`, fichier
   `donnees_test/references_test.csv` ; puis le même fichier une seconde fois ; puis un fichier
   `.txt`.

**Attendu** : premier import « n ajoutés… », second « 0 ajoutés, n mis à jour » ; le `.txt` est
refusé ; les modifications d'utilisateurs et de délais sont prises en compte.

- [ ] Conforme

### S20 · Messagerie réelle (facultatif)
Définir les variables `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD` dans le
terminal (voir le README), puis :
```
python manage.py tester_email votre.adresse@exemple.org
```
**Attendu** : le message d'essai arrive dans la boîte de réception.

- [ ] Conforme

---

## E. Présentation et installation

### S21 · Identité visuelle et affichage mobile
1. Parcourir : accueil, connexion, inscription, espace, catalogue, annonces, une demande,
   administration.
2. Réduire la fenêtre à la largeur d'un téléphone (environ 375 pixels).

**Attendu** : le logo de l'ENSPD apparaît en arrière-plan, flouté et discret, sur toutes les pages,
sans gêner la lecture ; les tableaux défilent horizontalement et les boutons restent utilisables.

- [ ] Conforme

### S22 · Installation à partir de zéro
Dans un dossier vide : cloner le dépôt, créer l'environnement virtuel, installer les dépendances,
`python manage.py migrate`, `python manage.py createsuperuser`, `python manage.py charger_demo`,
`python manage.py runserver`, puis lancer `verifier`.

**Attendu** : le site démarre sans autre manipulation et `verifier` finit par « TOUT EST VERT ».

- [ ] Conforme

---

## Synthèse

| Famille | Scénarios | Conformes |
|---|---|---|
| A. Comptes et accès | S1 à S7 | ☐ / 7 |
| B. Catalogue et demandes | S8 à S15 | ☐ / 8 |
| C. Annonces | S16 | ☐ / 1 |
| D. Automatismes et pilotage | S17 à S20 | ☐ / 4 |
| E. Présentation et installation | S21 à S22 | ☐ / 2 |

Testeur : ............................  Date : ............................
