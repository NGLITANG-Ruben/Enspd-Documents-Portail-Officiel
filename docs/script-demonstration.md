# Script de la vidéo de démonstration

Durée visée : **15 minutes** (version courte de 7 minutes en fin de document).
Chaque scène indique **ce qui est à l'écran**, **ce qui est dit** et **les captures à prendre**
(repères 📷 C01 à C18, listés dans la section 4).

---

## 1. Préparation avant d'enregistrer

**Données.** Dans le dossier du projet, environnement virtuel activé :
```
python manage.py charger_demo --effacer
python manage.py charger_demo
python manage.py runserver
```
Noter le **code de retrait** affiché par `charger_demo` (demande « prête à retirer » de Jean Mballa).
Mot de passe de tous les comptes de démonstration : `Demo-ENSPD-2026!`.

**Deux terminaux visibles.** Le premier fait tourner `runserver` : c'est là qu'apparaissent les
e-mails et les codes de connexion. Le second sert aux commandes (`verifier`, `envoyer_relances`).

**Trois sessions de navigateur ouvertes à l'avance**, pour ne pas perdre de temps en connexions :
| Fenêtre | Compte | Rôle dans la vidéo |
|---|---|---|
| A (navigateur principal) | aucun au départ | l'étudiant en direct (Sandrine Owona, qui s'inscrit) |
| B (autre navigateur) | `agent_scolarite`, déjà connecté | l'agent de la scolarité |
| C (fenêtre privée) | `agent_stages`, puis le super admin | le service des stages, l'administration |

Se connecter une fois dans B et C **avant** l'enregistrement (identifiant, mot de passe, code lu
dans le terminal). Les sessions durent plusieurs jours. Pendant la vidéo, **une seule** connexion
complète est montrée à l'écran : celle de l'étudiante, à la scène 3.

**Fichiers sur le Bureau** : `quitus.pdf` et `preuve.pdf` (de vrais PDF, n'importe lesquels),
`faux.docx` (un document Word quelconque).

**Écran** : 1920 × 1080, zoom du navigateur à 110–125 %, favoris masqués, notifications Windows
coupées (« Assistant de concentration »). Ne jamais afficher un vrai mot de passe de messagerie.

**Enregistrement** : OBS Studio (gratuit), une prise **par scène**, voix enregistrée en même temps.
On refait une scène sans tout recommencer, puis on assemble avec le logiciel de montage de votre
choix. Tester le micro avant.

---

## 2. Plan des scènes

| N° | Scène | Durée | Scénarios de recette couverts | Captures |
|---|---|---|---|---|
| 0 | Ouverture | 0:30 | S21 | C01 |
| 1 | Le problème et l'idée | 1:00 | | |
| 2 | Technologies et qualité | 1:00 | S22 | C18 |
| 3 | Inscription et validation automatique | 2:30 | S1, S3, S5 | C02, C03, C04, C05 |
| 4 | Catalogue et annonces | 1:00 | S8, S16 | C06, C15, C07 |
| 5 | Une demande avec pièces et son récépissé | 1:30 | S9 | C08, C10 |
| 6 | Le traitement par l'agent | 2:30 | S11, S15 | C11, C12, C09 |
| 7 | Retrait au guichet | 1:00 | S14 | C14 |
| 8 | Les cas particuliers | 1:30 | S4, S10, S12, S13 | C13 |
| 9 | Relances et statistiques | 1:00 | S17, S18 | C16 |
| 10 | Sécurité et administration | 1:00 | S6, S7, S19 | C17 |
| 11 | Conclusion | 1:00 | | |
| | **Total** | **14:30** | | |

S2 (inscription contrôlée par un agent) est montrée à la scène 8 avec Claire Etoundi. S20
(messagerie réelle) est facultative et n'est pas filmée.

---

## 3. Le script, scène par scène

### Scène 0 · Ouverture (0:30)
**À l'écran** : la page d'accueil, non connecté, le logo de l'ENSPD en arrière-plan. 📷 **C01**

**À dire** :
> Bonjour. Nous sommes Nestor Atangana Ayissi, Léaticia Djon et Ruben Nglitang, étudiants à l'École
> Nationale Supérieure Polytechnique de Douala. Dans le cadre du cours de Gestion de projet de génie
> logiciel du Docteur Maka Maka Ebenezer, année académique 2026-2027, nous vous présentons notre
> application : un portail de demandes de documents officiels de l'ENSPD.

### Scène 1 · Le problème et l'idée (1:00)
**À l'écran** : toujours la page d'accueil. On peut s'appuyer sur la phrase de présentation affichée.

**À dire** :
> Aujourd'hui, obtenir un relevé de notes, un certificat de scolarité ou un diplôme suppose de se
> déplacer, de faire la queue, et parfois de découvrir sur place que le document n'est pas
> disponible. Notre portail ne remplace pas la procédure officielle : le document reste sur papier,
> avec le cachet et la signature manuscrite du directeur. Ce que nous numérisons, c'est le
> processus autour. L'étudiant voit ce qui est disponible, dépose sa demande à distance avec ses
> pièces, suit son avancement, et ne se déplace que lorsque son document est prêt.

### Scène 2 · Technologies et qualité (1:00)
**À l'écran** :
1. VS Code : l'arborescence du projet (les cinq applications `comptes`, `verification`, `catalogue`,
   `demandes`, `annonces`).
2. Le terminal 2 : lancer `verifier` et attendre `TOUT EST VERT`. 📷 **C18**
3. GitHub : la liste des branches `main` et `dev`, une Pull Request avec sa coche verte.

**À dire** :
> L'application est développée avec Python et Django, Bootstrap pour l'interface et SQLite pour la
> base de données. Le code est organisé en cinq applications : les comptes, la vérification des
> inscriptions, le catalogue, les demandes et les annonces. Nous avons suivi un flux de travail Git
> rigoureux : une branche principale, une branche de test, et une branche par fonctionnalité,
> fusionnées par Pull Request. À chaque envoi, GitHub relance automatiquement plus de trois cents
> tests. Vous voyez ici le résultat : tout est vert.

### Scène 3 · Inscription et validation automatique (2:30)
**À l'écran** (fenêtre A) :
1. Cliquer sur « Inscription ». Remplir d'abord avec un **mauvais matricule** `19C078` et valider :
   l'erreur sur le format s'affiche. 📷 **C02** (formulaire rempli, avant l'envoi)
2. Corriger : nom `Owona`, prénom `Sandrine`, matricule `19g-90006`, promotion `2019`, preuve
   `preuve.pdf`, mot de passe. « Créer mon compte ».
3. Page « Vérification » : 📷 **C04**. Basculer sur le terminal 1 : l'e-mail avec le code.
4. Saisir le code. Arrivée sur l'espace : 📷 **C05** (message « validé automatiquement »).
5. En parallèle, montrer la page de connexion : 📷 **C03** (à prendre avant de se connecter, ou
   après s'être déconnecté).

**À dire** :
> Commençons par l'inscription. Le matricule ENSPD comporte huit caractères : l'année d'entrée sur
> deux chiffres, la lettre G, puis cinq chiffres. Si je me trompe de format, l'application me
> l'explique immédiatement. L'étudiante dépose aussi une preuve d'inscription, et l'application
> vérifie le contenu réel du fichier, pas seulement son extension. Un code à six chiffres est envoyé
> par e-mail : en développement, les e-mails s'affichent dans ce terminal. Je le saisis. Le système
> compare alors le nom, le matricule et la promotion aux listes officielles importées. Tout
> concorde : le compte est validé automatiquement. Dans le cas contraire, un agent de la scolarité
> contrôlera, et nous verrons cela plus tard. Il n'y a jamais de rejet automatique.
> Notez que la connexion se fait en deux étapes : le mot de passe, puis un code à usage unique.

### Scène 4 · Catalogue et annonces (1:00)
**À l'écran** (fenêtre A) : « Catalogue » 📷 **C06** ; « Annonces » 📷 **C15** (annonce épinglée,
boutons J'aime et Copier le lien) ; « Mes demandes » avec le bandeau d'annonce 📷 **C07**.

**À dire** :
> Le catalogue présente les neuf documents délivrés : pour chacun, le service qui le traite, sa
> périodicité, le délai moyen, les pièces à fournir et sa disponibilité. Aucun frais n'est demandé.
> Les annonces permettent à l'administration d'indiquer qu'un relevé est disponible à telle porte,
> qu'une entreprise recrute des stagiaires ou de publier des résultats de concours. Les étudiants
> peuvent aimer une annonce ou copier son lien, et l'annonce épinglée apparaît en bandeau sur le
> tableau de bord.

### Scène 5 · Une demande avec pièces et son récépissé (1:30)
**À l'écran** (fenêtre A) : « Nouvelle demande », document « Relevé de notes », année 2026-2027,
semestre 1, un motif, quitus `quitus.pdf` 📷 **C08**, « Envoyer la demande ». Sur la page de la
demande : statut « Soumise », historique, puis « Télécharger le récépissé (PDF) » et ouvrir le PDF
📷 **C10**. Refaire la même demande : message d'erreur de doublon.

**À dire** :
> Voici une demande. L'étudiante choisit le document, l'année et le semestre, explique le motif et
> dépose le quitus ou reçu de paiement, certifié par l'ENSPD : c'est le seul fichier obligatoire.
> La lettre au directeur est facultative. La demande reçoit un numéro de suivi et le statut
> « Soumise ». Elle peut télécharger un récépissé PDF avec ce numéro et un QR code. Et une seule
> demande active est possible par document et par période : si je recommence, l'application me le
> refuse, ce qui garde la traçabilité intacte.

### Scène 6 · Le traitement par l'agent (2:30)
**À l'écran** (fenêtre B, agent de la scolarité) :
1. « Demandes à traiter » : les compteurs, les filtres. Ouvrir la demande de Sandrine, cliquer sur le
   quitus pour montrer qu'on le consulte.
2. « Prendre en charge », puis « Valider les pièces ». 📷 **C12** (panneau « Traitement »,
   à prendre sur la demande de Jean Mballa « Certificat de scolarité » si besoin)
3. Lieu « Porte 12 », « Document signé : mettre à disposition ». Montrer les e-mails dans le
   terminal 1 à chaque étape.
4. Fenêtre C (agent des stages) : le tableau de bord avec l'étiquette « En retard ». 📷 **C11**
5. Fenêtre A (étudiante) : la demande est « Prête à retirer » avec le code de retrait.
   📷 **C09** (à prendre sur la demande de Jean Mballa, connecté en `22G90001`)

**À dire** :
> Côté agent, chacun ne voit que les demandes de son service. Le tableau de bord montre les
> compteurs et permet de filtrer et de chercher. Les demandes restées plus de sept jours sans
> réponse portent une étiquette « En retard ». J'ouvre la demande, je consulte le quitus, je la
> prends en charge, je valide les pièces. Le document suit ensuite son circuit physique : cachet
> puis signature du directeur. Quand il est signé, je le mets à disposition en indiquant le lieu de
> retrait. À chaque étape, l'étudiante reçoit un e-mail, et chaque changement est enregistré dans
> l'historique avec son auteur et sa date. L'étudiante voit maintenant son code de retrait. L'agent,
> lui, ne le voit jamais.

### Scène 7 · Retrait au guichet (1:00)
**À l'écran** (fenêtre B) : « Retrait au guichet », saisir le code **en minuscules avec un tiret au
milieu**, « Rechercher » 📷 **C14**, vérifier l'identité, « Confirmer la remise du document ».
Ressaisir le même code : « Code inconnu ».

**À dire** :
> Au guichet, l'étudiante présente son code et une pièce d'identité. L'agent saisit le code, et la
> saisie est tolérante : majuscules, minuscules, tirets. L'application affiche l'identité de
> l'étudiante pour que l'agent la vérifie, puis il confirme la remise. Le statut passe à « Retirée ».
> Le même code ne peut plus servir, et après une dizaine de codes faux l'agent est bloqué quelques
> minutes.

### Scène 8 · Les cas particuliers (1:30)
**À l'écran** :
1. Fenêtre B : « Inscriptions à valider » : le dossier de Claire Etoundi, « Nom proche mais pas
   identique » avec le score, « Voir la preuve », « Valider ». 📷 **C13**
2. Fenêtre B : sur une demande en vérification, « Demander une correction » sans commentaire
   (refus), puis avec un commentaire.
3. Fenêtre A (connecté en `23G90002`) : la demande « Pièces à corriger », « Déposer une nouvelle
   pièce ».
4. Une demande « Soumise » : « Annuler la demande ».

**À dire** :
> Quelques cas particuliers. Quand l'inscription ne correspond pas exactement aux listes, l'agent
> voit le score de ressemblance et la preuve déposée, et décide. Si une pièce est illisible, l'agent
> demande une correction avec une précision obligatoire, et l'étudiant redépose son fichier : la
> demande repart en vérification. Un rejet exige toujours un motif. Enfin, l'étudiant peut annuler
> une demande tant qu'elle n'a pas été prise en charge. Toutes les transitions autorisées sont
> définies à un seul endroit du code : aucun statut ne peut être sauté.

### Scène 9 · Relances et statistiques (1:00)
**À l'écran** : terminal 2 : `python manage.py envoyer_relances --simulation`, puis
`python manage.py envoyer_relances`, puis une troisième fois. Montrer l'e-mail dans le terminal 1.
Fenêtre C connectée en super admin : bouton « Statistiques ». 📷 **C16**

**À dire** :
> Pour les demandes sans réponse depuis une semaine, une commande automatique prévient l'étudiant
> par e-mail et ne le fait qu'une fois par période d'attente : la seconde exécution n'envoie rien.
> Le super admin dispose d'une page de statistiques : les demandes par statut, par service et par
> document, les retards, et le délai moyen jusqu'à la mise à disposition.

### Scène 10 · Sécurité et administration (1:00)
**À l'écran** :
1. Page de connexion : cinq mauvais mots de passe pour `24G90003`, puis le bon : « Trop de
   tentatives ».
2. Fenêtre A connectée en étudiante : taper `/verification/inscriptions/` dans la barre d'adresse :
   page « 403 Forbidden ».
3. Fenêtre C (super admin) : l'administration 📷 **C17**, « Limites de tentatives » : supprimer la
   ligne pour débloquer ; « Types de documents » : modifier un délai ; « Références étudiants » :
   le bouton d'import CSV.

**À dire** :
> Côté sécurité, après cinq échecs de mot de passe, la connexion est bloquée quinze minutes, même
> avec le bon mot de passe, et le message ne révèle pas si le compte existe. Chaque rôle n'accède
> qu'à ses pages : un étudiant qui tente d'ouvrir l'espace des agents reçoit une erreur 403. Les
> fichiers déposés sont stockés dans un dossier privé, jamais servi directement. L'administration
> permet au super admin de débloquer un compte, de modifier le catalogue et d'importer les listes
> officielles au format CSV.

### Scène 11 · Conclusion (1:00)
**À l'écran** : retour sur la page d'accueil, ou sur le README du dépôt GitHub avec les captures.

**À dire** :
> Pour conclure : nous avons conçu et réalisé un portail qui supprime les déplacements inutiles,
> rend chaque demande traçable et garde la procédure officielle intacte. Il est couvert par plus de
> trois cents tests automatiques et livré avec sa documentation et ses scénarios de recette. Il
> reste des limites, que nous assumons : pas de réinitialisation du mot de passe en libre-service,
> pas de commentaires sur les annonces, et un envoi d'e-mails réel à configurer pour la mise en
> production. Parmi les évolutions possibles : le code par SMS ou WhatsApp, et la signature
> numérique des documents. Merci de votre attention.

---

## 4. Plan des captures d'écran

À prendre **pendant** l'enregistrement (ou lors d'un passage à blanc). Outil Windows :
`Windows + Maj + S`, choisir « Capture rectangulaire », encadrer **le contenu du navigateur sans la
barre d'onglets**, puis ouvrir Paint, `Ctrl+V`, « Enregistrer sous » PNG. Largeur conseillée :
1200 à 1600 pixels. Nom de fichier **exact**, à placer dans `docs/captures/`.

| ID | Fichier | Page | Compte et situation |
|---|---|---|---|
| C01 | `01-accueil.png` | Page d'accueil | Non connecté |
| C02 | `02-inscription.png` | Formulaire d'inscription | Rempli (Sandrine Owona), avant l'envoi |
| C03 | `03-connexion.png` | Connexion | Non connecté |
| C04 | `04-code.png` | « Vérification » | Page de saisie du code |
| C05 | `05-espace-etudiant.png` | Espace étudiant | Compte validé automatiquement, boutons visibles |
| C06 | `06-catalogue.png` | Catalogue | Connecté en étudiant |
| C07 | `07-mes-demandes.png` | Mes demandes | `22G90001`, bandeau d'annonce visible |
| C08 | `08-nouvelle-demande.png` | Nouvelle demande | Formulaire rempli |
| C09 | `09-detail-demande.png` | Détail d'une demande | `22G90001`, « Prête à retirer », code et historique |
| C10 | `10-recepisse.png` | Récépissé PDF | Le PDF ouvert dans le navigateur |
| C11 | `11-agent-tableau.png` | Demandes à traiter | `agent_stages`, étiquette « En retard » visible |
| C12 | `12-agent-traitement.png` | Détail avec panneau « Traitement » | `agent_scolarite`, demande « En vérification » |
| C13 | `13-agent-inscriptions.png` | Inscriptions à valider | `agent_scolarite`, dossier de Claire Etoundi |
| C14 | `14-agent-retrait.png` | Retrait au guichet | Après « Rechercher », identité affichée |
| C15 | `15-annonces.png` | Annonces | Annonce épinglée visible |
| C16 | `16-statistiques.png` | Statistiques | Super admin |
| C17 | `17-administration.png` | Administration Django | Page d'accueil de l'administration, logo visible |
| C18 | `18-tests.png` | Terminal | `verifier` terminé par `TOUT EST VERT` |

Contrôles avant d'enregistrer le fichier : aucune donnée réelle visible (e-mail ou mot de passe
personnel), zoom du navigateur cohérent d'une capture à l'autre, fenêtre non réduite.

---

## 5. Version courte (7 minutes)

Scènes **0, 1, 3, 5, 6, 7, 11**, en raccourcissant les phrases : on garde l'inscription avec
validation automatique, la demande, le traitement par l'agent, le retrait et la conclusion. Les
captures restent à prendre dans tous les cas.
