# Conception du portail de demandes de documents officiels de l'ENSPD

Ce document regroupe la conception validée du projet. Les schémas sont écrits en Mermaid : GitHub les affiche directement comme des dessins.

## 1. Principe

Le portail ne remplace pas la procédure officielle (vérification, cachet, signature manuscrite du directeur). Il numérise le **processus** autour du document papier : catalogue, demande à distance avec pièces jointes, suivi, notifications, retrait par code. Aucun frais n'est prévu pour le retrait ou la signature d'un document.

## 2. Acteurs et cas d'utilisation

```mermaid
flowchart LR
  E(["Étudiant ou ancien étudiant"])
  S(["Agent scolarité"])
  T(["Agent stages"])
  A(["Agent affaires académiques"])
  X(["Super admin"])

  E --> E1["S'inscrire avec matricule et preuve"]
  E --> E2["Se connecter avec mot de passe et code OTP"]
  E --> E3["Consulter le catalogue et les annonces"]
  E --> E4["Faire une demande avec pièces jointes"]
  E --> E5["Suivre le statut, annuler si Soumise"]
  E --> E6["Retirer son document avec son code"]
  E --> E7["Aimer une annonce, copier son lien"]

  S --> S1["Valider les inscriptions douteuses"]
  S --> S2["Traiter relevés, certificats, attestations, diplômes"]
  S --> S3["Changer le statut, rejeter avec motif"]
  S --> S4["Confirmer le retrait par code"]

  T --> T1["Traiter dossiers de stage et lettres de recommandation"]
  T --> T2["Publier les annonces de stage"]
  T --> T3["Confirmer le retrait par code"]

  A --> A1["Publier les annonces officielles"]
  A --> A2["Publier les résultats de concours"]

  X --> X1["Gérer les comptes et les rôles"]
  X --> X2["Gérer le catalogue des documents"]
  X --> X3["Importer les listes de référence"]
  X --> X4["Accéder aux fonctions de tous les rôles"]

  S --> S5["Publier les annonces de retrait et de signature"]
  T --> T4["Publier les annonces de retrait et de signature"]
```

Liens logiques :
- « Faire une demande » inclut toujours le dépôt du quitus ou reçu de paiement.
- Le dépôt de la lettre au directeur est une extension : il n'a lieu que si le document est introuvable ou si la demande est spéciale.

## 3. Modèle de données

```mermaid
erDiagram
  UTILISATEUR ||--o{ DEMANDE : fait
  TYPE_DOCUMENT ||--o{ DEMANDE : concerne
  DEMANDE ||--o{ PIECE_JOINTE : contient
  DEMANDE ||--o{ HISTORIQUE_STATUT : trace
  UTILISATEUR ||--o{ HISTORIQUE_STATUT : effectue
  UTILISATEUR ||--o{ ANNONCE : publie
  ANNONCE ||--o{ LIKE_ANNONCE : recoit
  UTILISATEUR ||--o{ LIKE_ANNONCE : donne
  UTILISATEUR ||--o{ CODE_OTP : recoit

  UTILISATEUR {
    int id PK
    string nom_complet
    string email UK
    string matricule UK
    string role
    string statut_compte
    string preuve_inscription
    string niveau_promotion
    string methode_validation
    float score_correspondance
    date date_inscription
    boolean email_verifie
  }
  TYPE_DOCUMENT {
    int id PK
    string nom
    string periodicite
    string service
    int delai_jours
    string pieces_requises
    boolean disponible
  }
  DEMANDE {
    int id PK
    string numero_suivi UK
    int etudiant_id FK
    int type_document_id FK
    string annee_academique
    string periode
    string motif
    string statut
    string motif_rejet
    string code_retrait
    string lieu_retrait
    datetime date_relance
    datetime date_creation
    datetime date_modification
  }
  PIECE_JOINTE {
    int id PK
    int demande_id FK
    string categorie
    string fichier
    datetime date_depot
    string nom_original
  }
  HISTORIQUE_STATUT {
    int id PK
    int demande_id FK
    int auteur_id FK
    string ancien_statut
    string nouveau_statut
    string commentaire
    datetime date
  }
  ANNONCE {
    int id PK
    int auteur_id FK
    string titre
    string contenu
    string categorie
    string service
    string lieu
    boolean epinglee
    boolean archivee
    int nb_partages
    datetime date_publication
  }
  LIKE_ANNONCE {
    int id PK
    int annonce_id FK
    int utilisateur_id FK
  }
  CODE_OTP {
    int id PK
    int utilisateur_id FK
    string code_hache
    datetime expiration
    boolean utilise
    int tentatives
  }
  REFERENCE_ETUDIANT {
    int id PK
    string nom_affiche
    string nom_normalise
    string matricule UK
    string promotion
    string filiere
    string source
    date date_import
  }
```

Notes :
- `REFERENCE_ETUDIANT` contient les listes importées (concours, inscriptions). Elle n'a pas de lien direct avec `UTILISATEUR` : le moteur de vérification compare les valeurs saisies à cette table.
- `date_relance` mémorise l'envoi de l'e-mail de retard, pour ne pas le renvoyer chaque jour.
- Contrainte d'unicité à appliquer : une seule demande active par étudiant, type de document, année académique et période.
- Les codes OTP sont stockés hachés, avec une expiration de 10 minutes.
- Les périodes valent semestre_1, semestre_2, annee, fin_cycle ou sur_demande. Les pièces sont stockées sous un nom aléatoire, hors du dossier public.

## 4. Cycle de vie d'une demande

```mermaid
stateDiagram-v2
  state "Soumise" as Soumise
  state "En vérification" as EnVerification
  state "Pièces à corriger" as PiecesACorriger
  state "En attente de signature" as EnAttenteSignature
  state "Prête à retirer" as PreteARetirer
  state "Retirée" as Retiree
  state "Rejetée" as Rejetee
  state "Annulée" as Annulee

  [*] --> Soumise
  Soumise --> Annulee : Annulation par l'étudiant
  Soumise --> EnVerification : Prise en charge par l'agent
  EnVerification --> PiecesACorriger : Pièce illisible ou manquante
  PiecesACorriger --> EnVerification : Nouveau dépôt de l'étudiant
  EnVerification --> EnAttenteSignature : Pièces validées
  EnVerification --> Rejetee : Rejet avec motif
  EnAttenteSignature --> Rejetee : Rejet avec motif
  EnAttenteSignature --> PreteARetirer : Cachet et signature faits
  PreteARetirer --> Retiree : Code saisi au guichet
  Annulee --> [*]
  Rejetee --> [*]
  Retiree --> [*]
```

Règles :
- Chaque transition crée une ligne dans `HISTORIQUE_STATUT` et envoie un e-mail à l'étudiant.
- Les statuts Annulée, Rejetée et Retirée sont définitifs. Un étudiant rejeté dépose une nouvelle demande.
- Une demande sans changement de statut depuis 7 jours déclenche un e-mail d'information à l'étudiant et une étiquette « En retard » chez l'agent.
- Les transitions autorisées sont définies à un seul endroit (`TRANSITIONS`, dans `demandes/services.py`). Tout changement de statut passe par `changer_statut`, qui enregistre l'historique et envoie l'e-mail après validation de la transaction.
- Le code de retrait n'est affiché qu'au propriétaire de la demande. L'agent le saisit au guichet pour confirmer la remise.
- Le statut n'est pas modifiable à la main dans l'administration.
- Une demande est « en retard » quand elle attend le personnel (Soumise, En vérification, En attente de signature) sans changement de statut depuis 7 jours. Le tableau de bord de l'agent la signale d'une étiquette.
- Chaque agent ne voit que les demandes du service qui traite le type de document (scolarité ou stages). Le super admin voit tout. Les autres rôles n'ont aucun accès aux demandes.
- Le retrait au guichet se fait en saisissant le code de retrait. Le code est unique, de 8 caractères sans lettres ambiguës, et ne sert qu'une fois.


## 5. Scénario : inscription et vérification automatique

```mermaid
sequenceDiagram
  actor E as Étudiant
  participant P as Portail
  participant M as Moteur de vérification
  actor A as Agent scolarité
  E->>P: Formulaire (nom, matricule, promotion, preuve)
  P-->>E: Code OTP envoyé par e-mail
  E->>P: Saisie du code
  P->>M: Comparer nom, matricule, promotion
  M-->>P: Score et décision
  alt Correspondance forte
    P-->>E: Compte validé automatiquement
  else Doute ou aucun résultat
    P->>A: Dossier à vérifier avec la preuve
    A-->>P: Valider ou refuser
    P-->>E: Notification par e-mail
  end
```

Règles du moteur de vérification :
- Comparaison insensible à la casse et aux accents, ordre des noms indifférent, ponctuation ignorée.
- Matricule normalisé (majuscules, sans espaces ni tirets) et comparé exactement.
- Matricule trouvé, nom d'au moins 90 % de ressemblance et promotion identique : validation automatique.
- Tous les autres cas : vérification manuelle par l'agent, avec le score affiché. Aucun rejet automatique.
- Un seul compte par matricule.

## 6. Scénario : demande d'un document

```mermaid
sequenceDiagram
  actor E as Étudiant
  participant P as Portail
  actor A as Agent du service
  E->>P: Choisir document, période et motif
  E->>P: Déposer quitus (et lettre si nécessaire)
  P-->>E: Récépissé PDF avec numéro de suivi
  P->>A: Nouvelle demande (Soumise)
  A->>P: Passer en vérification
  alt Pièces illisibles ou manquantes
    P-->>E: E-mail de correction des pièces
    E->>P: Nouveau dépôt
  else Document introuvable ou refusé
    A->>P: Rejeter avec motif
    P-->>E: E-mail avec le motif du rejet
  end
  A->>P: Passer en attente de signature
  Note over A: Cachet et signature du directeur sur le papier
  A->>P: Marquer prête à retirer
  P-->>E: E-mail avec lieu, horaires et code de retrait
  E->>A: Se présente avec le code et sa pièce d'identité
  A->>P: Saisir le code pour confirmer
  P-->>E: Statut Retirée
```

## 7. Catalogue initial

| Document | Périodicité | Service |
|---|---|---|
| Relevé de notes | Par semestre | Scolarité |
| Certificat de scolarité | Par année | Scolarité |
| Attestation de fin d'études | À l'issue du cursus | Scolarité |
| Diplôme de Licence (L3, sciences de l'ingénieur) | Fin de cycle | Scolarité |
| Diplôme de Master Recherche (M2) | Fin de cycle | Scolarité |
| Diplôme de Master Professionnel (M2) | Fin de cycle | Scolarité |
| Diplôme d'ingénieur (après 5 ans) | Fin de cycle | Scolarité |
| Lettre de recommandation | Sur demande | Stages |
| Dossier de mise en stage | Sur demande | Stages |

Pièces demandées : quitus et reçus de paiement (copie certifiée par l'ENSPD) pour tous les documents, et lettre adressée au directeur si le document est introuvable ou si la demande est spéciale. Formats PDF, JPG et PNG, 5 Mo maximum par fichier.


## Annonces

- Quatre catégories : annonce officielle, retrait et signature, stages, résultats de concours.
- Publication selon le rôle : scolarité (retrait et signature), stages (stages, retrait et signature), affaires académiques (officielle, concours), super admin (toutes). Un agent gère les annonces de ses catégories, y compris celles d'un collègue.
- Lecture réservée aux comptes validés. Les annonces sont épinglables et archivables ; une annonce archivée n'est plus épinglée, mais reste consultable.
- Un seul « J'aime » par utilisateur et par annonce, retirable. Le compteur de partages mesure les copies de lien, une fois par session et par annonce.
- Le bandeau du tableau de bord de l'étudiant affiche l'annonce épinglée, sinon la plus récente.
- Pas de commentaires (évolution future).

## Relance et statistiques

- La commande `python manage.py envoyer_relances` prévient par e-mail l'étudiant dont la demande attend le personnel (Soumise, En vérification, En attente de signature) sans changement de statut depuis 7 jours. L'option `--simulation` compte les relances sans rien envoyer.
- Une seule relance est envoyée par période d'attente : `date_relance` mémorise l'envoi, et une nouvelle relance n'est possible qu'après un changement de statut suivi de 7 jours sans évolution. La relance est réservée en base avant l'envoi, ce qui évite les doublons si deux exécutions se chevauchent. Un envoi en échec est retenté à l'exécution suivante.
- La relance ne modifie ni le statut ni l'historique : la demande reste signalée « En retard » chez l'agent.
- Le super admin dispose d'une page de statistiques : demandes par statut, par service et par document, demandes en retard, reçues sur 30 jours, comptes à valider et délai moyen jusqu'à la mise à disposition.

## Sécurité

- Connexion : 5 échecs en 15 minutes pour un même identifiant et une même adresse IP bloquent 15 minutes, même avec le bon mot de passe. Un identifiant inconnu est compté de la même façon et reçoit le même message. Code de retrait : 10 codes faux en 10 minutes bloquent l'agent 10 minutes. Les compteurs sont en base, avec des clés hachées.
- Code OTP : 6 chiffres, valable 10 minutes, stocké haché, 5 essais, un renvoi par minute. Un nouveau code invalide l'ancien.
- Fichiers déposés : formats PDF, JPG, PNG, 5 Mo maximum, contenu vérifié, nom de stockage aléatoire, dossier privé jamais servi directement, accès contrôlé à chaque téléchargement. La preuve d'inscription suit les mêmes règles que les pièces des demandes.
- Production : variables d'environnement, refus de démarrer sans clé secrète ni hôtes autorisés, HTTPS forcé, cookies sécurisés, HSTS. Le contrôle officiel de déploiement de Django est exécuté par les tests. hôtes autorisés : serveur d'envoi d'e-mails (SMTP) déclaré
- Pas de réinitialisation du mot de passe en libre-service : le super admin le réinitialise depuis l'administration (évolution future).

## Matricule

Un matricule ENSPD comporte 8 caractères : l'année d'entrée sur 2 chiffres, la lettre G, puis un numéro de 00001 à 99999 (exemple : 22G00500). Il est normalisé (majuscules, sans espaces ni séparateurs) puis contrôlé à l'inscription.

## Identité visuelle et démonstration

Le logo de l'ENSPD s'affiche en arrière-plan flouté sur toutes les pages, y compris l'administration. La commande `charger_demo`, réservée au développement, charge des données fictives pour la démonstration et la recette.

## 8. Hors périmètre (évolutions futures)

- Commentaires sur les annonces, avec modération.
- OTP par SMS ou WhatsApp.
- Paiement en ligne.
- Documents PDF signés numériquement.
- Lecture automatique de listes scannées par une IA.


