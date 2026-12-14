from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from annonces.models import Annonce, Categorie
from catalogue.models import TypeDocument
from comptes.models import Utilisateur
from demandes.models import Demande, HistoriqueStatut, Periode, PieceJointe, Statut
from demandes.services import generer_code_unique
from verification.models import ReferenceEtudiant

DOMAINE = "demo.enspd.local"
MOT_DE_PASSE = "Demo-ENSPD-2026!"
SOURCE = "Démo"
COURANTE = "2026-2027"
PRECEDENTE = "2025-2026"
PDF = b"%PDF-1.4\n% document de demonstration\n"

R = Utilisateur.Role
S = Statut

AGENTS = [
    ("agent_scolarite", "Agent", "Scolarité", R.AGENT_SCOLARITE),
    ("agent_stages", "Agent", "Stages", R.AGENT_STAGES),
    ("agent_affaires", "Agent", "Affaires académiques", R.AGENT_AFFAIRES),
]

# matricule, prénom, nom, promotion, statut du compte
ETUDIANTS = [
    ("22G90001", "Jean", "Mballa", "2022", Utilisateur.StatutCompte.VALIDE),
    ("23G90002", "Marie", "Ngo", "2023", Utilisateur.StatutCompte.VALIDE),
    ("24G90003", "Paul", "Tchoua", "2024", Utilisateur.StatutCompte.VALIDE),
    ("21G90004", "Claire", "Etoundi", "2021", Utilisateur.StatutCompte.EN_ATTENTE),
]

# nom affiché, matricule, promotion, filière
REFERENCES = [
    ("MBALLA Jean", "22G90001", "2022", "Génie civil"),
    ("NGO Marie", "23G90002", "2023", "Génie électrique"),
    ("TCHOUA Paul", "24G90003", "2024", "Génie informatique"),
    ("ETOUNDI Marie-Claire", "21G90004", "2021", "Génie civil"),
    ("KAMGA Alice", "20G90005", "2020", "Génie des procédés"),
    ("OWONA Sandrine", "19G90006", "2019", "Génie informatique"),
]

# matricule, document, année, période, statut final, ancienneté en jours
DEMANDES = [
    ("22G90001", "Relevé de notes", COURANTE, Periode.SEMESTRE_1, S.PRETE_A_RETIRER, 3),
    ("22G90001", "Certificat de scolarité", COURANTE, Periode.ANNEE, S.EN_VERIFICATION, 3),
    ("23G90002", "Lettre de recommandation", COURANTE, Periode.SUR_DEMANDE, S.SOUMISE, 10),
    ("23G90002", "Relevé de notes", PRECEDENTE, Periode.SEMESTRE_2, S.PIECES_A_CORRIGER, 6),
    ("24G90003", "Certificat de scolarité", PRECEDENTE, Periode.ANNEE, S.EN_ATTENTE_SIGNATURE, 5),
    ("24G90003", "Dossier de mise en stage", COURANTE, Periode.SUR_DEMANDE, S.SOUMISE, 1),
    ("24G90003", "Relevé de notes", PRECEDENTE, Periode.SEMESTRE_1, S.RETIREE, 40),
]

PARCOURS = {
    S.SOUMISE: [S.SOUMISE],
    S.EN_VERIFICATION: [S.SOUMISE, S.EN_VERIFICATION],
    S.PIECES_A_CORRIGER: [S.SOUMISE, S.EN_VERIFICATION, S.PIECES_A_CORRIGER],
    S.EN_ATTENTE_SIGNATURE: [S.SOUMISE, S.EN_VERIFICATION, S.EN_ATTENTE_SIGNATURE],
    S.PRETE_A_RETIRER: [S.SOUMISE, S.EN_VERIFICATION, S.EN_ATTENTE_SIGNATURE, S.PRETE_A_RETIRER],
    S.RETIREE: [
        S.SOUMISE, S.EN_VERIFICATION, S.EN_ATTENTE_SIGNATURE, S.PRETE_A_RETIRER, S.RETIREE,
    ],
}

# auteur, catégorie, titre, contenu, service, lieu, épinglée
ANNONCES = [
    (
        "agent_affaires", Categorie.OFFICIELLE, "Rentrée académique 2026-2027",
        "La rentrée est fixée au lundi suivant la publication du calendrier officiel. "
        "Consultez les panneaux d'affichage pour les emplois du temps.",
        "Affaires académiques", "", True,
    ),
    (
        "agent_scolarite", Categorie.RETRAIT, "Relevés de notes du semestre 1 disponibles",
        "Les relevés de notes du semestre 1 sont à retirer au service de la scolarité. "
        "Les quitus et reçus de paiement se font signer à la même porte.",
        "Scolarité", "Porte 12", False,
    ),
    (
        "agent_stages", Categorie.STAGES, "Entreprise partenaire : stagiaires recherchés",
        "Une entreprise partenaire sollicite des stagiaires en génie informatique. "
        "Les intéressés déposent leur candidature à la porte indiquée.",
        "Service des stages", "Porte 5", False,
    ),
    (
        "agent_affaires", Categorie.CONCOURS, "Résultats du concours d'entrée en première année",
        "Les résultats du concours sont affichés. La liste des admis est consultable "
        "au service des affaires académiques.",
        "Affaires académiques", "Porte 3", False,
    ),
]


class Command(BaseCommand):
    help = (
        "Charge des données fictives de démonstration (comptes, demandes, annonces). "
        "Réservé au développement. Option --effacer pour les supprimer."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--effacer", action="store_true", help="Supprime les données de démonstration."
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Cette commande n'est disponible qu'en développement.")
        if options["effacer"]:
            self.effacer()
            return
        with transaction.atomic():
            codes = self.charger()
        self.afficher(codes)

    # -- chargement ------------------------------------------------------------

    def charger(self):
        agents = {}
        for identifiant, prenom, nom, role in AGENTS:
            agents[identifiant] = self.utilisateur(
                identifiant, f"{identifiant}@{DOMAINE}", prenom, nom, role=role
            )
        etudiants = {}
        for matricule, prenom, nom, promotion, statut in ETUDIANTS:
            etudiant = self.utilisateur(
                matricule, f"{matricule.lower()}@{DOMAINE}", prenom, nom,
                role=R.ETUDIANT, matricule=matricule, niveau_promotion=promotion,
                statut_compte=statut,
            )
            if statut == Utilisateur.StatutCompte.EN_ATTENTE and not etudiant.preuve_inscription:
                etudiant.preuve_inscription.save("preuve-demo.pdf", ContentFile(PDF), save=True)
            etudiants[matricule] = etudiant
        for nom, matricule, promotion, filiere in REFERENCES:
            ReferenceEtudiant.objects.update_or_create(
                matricule=matricule,
                defaults={
                    "nom_affiche": nom, "promotion": promotion,
                    "filiere": filiere, "source": SOURCE,
                },
            )
        for auteur, categorie, titre, contenu, service, lieu, epinglee in ANNONCES:
            Annonce.objects.get_or_create(
                titre=titre,
                defaults={
                    "auteur": agents[auteur], "categorie": categorie, "contenu": contenu,
                    "service": service, "lieu": lieu, "epinglee": epinglee,
                },
            )
        codes = []
        if not Demande.objects.filter(etudiant__in=etudiants.values()).exists():
            for matricule, document, annee, periode, statut, jours in DEMANDES:
                demande = self.demande(etudiants[matricule], document, annee, periode, statut, jours)
                if statut == S.PRETE_A_RETIRER:
                    codes.append((demande.numero_suivi, demande.code_retrait))
        return codes

    def utilisateur(self, identifiant, courriel, prenom, nom, **champs):
        utilisateur, cree = Utilisateur.objects.get_or_create(
            username=identifiant,
            defaults={
                "email": courriel, "first_name": prenom, "last_name": nom,
                "email_verifie": True, **champs,
            },
        )
        if cree:
            utilisateur.set_password(MOT_DE_PASSE)
            utilisateur.save()
        return utilisateur

    def demande(self, etudiant, document, annee, periode, statut, jours):
        maintenant = timezone.now()
        debut = maintenant - timedelta(days=jours)
        etapes = PARCOURS[statut]
        demande = Demande.objects.create(
            etudiant=etudiant,
            type_document=TypeDocument.objects.get(nom=document),
            annee_academique=annee,
            periode=periode,
            motif="Demande de démonstration",
        )
        miseajour = {"date_creation": debut, "statut": statut}
        if statut in (S.PRETE_A_RETIRER, S.RETIREE):
            miseajour["code_retrait"] = generer_code_unique()
            miseajour["lieu_retrait"] = "Porte 12"
        Demande.objects.filter(pk=demande.pk).update(**miseajour)
        demande.refresh_from_db()

        fin = maintenant - timedelta(days=1)
        for i, etape in enumerate(etapes):
            date = debut if len(etapes) == 1 else debut + (fin - debut) * i / (len(etapes) - 1)
            ligne = HistoriqueStatut.objects.create(
                demande=demande,
                ancien_statut=etapes[i - 1] if i else "",
                nouveau_statut=etape,
                auteur=etudiant if i == 0 else None,
                commentaire=(
                    "Quitus illisible, merci de le déposer de nouveau."
                    if etape == S.PIECES_A_CORRIGER else ""
                ),
            )
            HistoriqueStatut.objects.filter(pk=ligne.pk).update(date=date)

        piece = PieceJointe(
            demande=demande, categorie=PieceJointe.Categorie.QUITUS,
            nom_original="quitus-demo.pdf",
        )
        piece.fichier.save("quitus-demo.pdf", ContentFile(PDF), save=True)
        return demande

    # -- affichage et suppression ----------------------------------------------

    def afficher(self, codes):
        ecrire = self.stdout.write
        ecrire("Données de démonstration prêtes. Mot de passe de tous les comptes : " + MOT_DE_PASSE)
        ecrire("")
        ecrire("Agents : " + ", ".join(identifiant for identifiant, *_ in AGENTS))
        ecrire("Étudiants : " + ", ".join(matricule for matricule, *_ in ETUDIANTS))
        if codes:
            ecrire("")
            for numero, code in codes:
                ecrire(f"Demande prête à retirer {numero} : code de retrait {code}")
        ecrire("")
        ecrire("Pour tout supprimer : python manage.py charger_demo --effacer")

    def effacer(self):
        demo = Utilisateur.objects.filter(email__endswith="@" + DOMAINE)
        with transaction.atomic():
            Demande.objects.filter(etudiant__in=demo).delete()
            Annonce.objects.filter(auteur__in=demo).delete()
            ReferenceEtudiant.objects.filter(source=SOURCE).delete()
            demo.delete()
        self.stdout.write(
            "Données de démonstration supprimées (les fichiers déposés restent dans "
            "fichiers_prives/ ; supprimez-les à la main si besoin)."
        )
