import re
import secrets

from django.db import transaction

from . import notifications
from .models import Demande, HistoriqueStatut, PieceJointe, Statut

# Alphabet sans 0, O, 1, I : le code est lu à voix haute ou recopié au guichet.
ALPHABET_CODE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
LONGUEUR_CODE = 8

# Pattern State : la seule définition des passages autorisés.
TRANSITIONS = {
    Statut.SOUMISE: (Statut.ANNULEE, Statut.EN_VERIFICATION),
    Statut.EN_VERIFICATION: (
        Statut.PIECES_A_CORRIGER,
        Statut.EN_ATTENTE_SIGNATURE,
        Statut.REJETEE,
    ),
    Statut.PIECES_A_CORRIGER: (Statut.EN_VERIFICATION,),
    Statut.EN_ATTENTE_SIGNATURE: (Statut.PRETE_A_RETIRER, Statut.REJETEE),
    Statut.PRETE_A_RETIRER: (Statut.RETIREE,),
}

# Boutons de l'agent : nom -> (statuts de départ, statut visé, libellé, commentaire exigé).
# L'annulation et le redépôt appartiennent à l'étudiant et n'y figurent pas.
ACTIONS_AGENT = {
    "prendre_en_charge": (
        (Statut.SOUMISE,), Statut.EN_VERIFICATION, "Prendre en charge", False,
    ),
    "demander_correction": (
        (Statut.EN_VERIFICATION,), Statut.PIECES_A_CORRIGER,
        "Demander une correction", True,
    ),
    "valider_pieces": (
        (Statut.EN_VERIFICATION,), Statut.EN_ATTENTE_SIGNATURE,
        "Valider les pièces", False,
    ),
    "mettre_a_disposition": (
        (Statut.EN_ATTENTE_SIGNATURE,), Statut.PRETE_A_RETIRER,
        "Document signé : mettre à disposition", False,
    ),
    "rejeter": (
        (Statut.EN_VERIFICATION, Statut.EN_ATTENTE_SIGNATURE), Statut.REJETEE,
        "Rejeter", True,
    ),
}


class TransitionInterdite(Exception):
    """Changement de statut impossible ou incomplet."""


def actions_disponibles(demande):
    """Les boutons que l'agent peut afficher pour le statut actuel de la demande."""
    cibles = TRANSITIONS.get(Statut(demande.statut), ())
    return [
        {"nom": nom, "libelle": libelle, "exige_commentaire": exige}
        for nom, (sources, cible, libelle, exige) in ACTIONS_AGENT.items()
        if demande.statut in sources and cible in cibles
    ]


def generer_code():
    return "".join(secrets.choice(ALPHABET_CODE) for _ in range(LONGUEUR_CODE))


def generer_code_unique():
    """Un code jamais attribué à une autre demande."""
    while True:
        code = generer_code()
        if not Demande.objects.filter(code_retrait=code).exists():
            return code


def normaliser_code(valeur):
    """Majuscules, sans espaces ni tirets : 'abcd-2345' devient 'ABCD2345'."""
    return re.sub(r"[^A-Za-z0-9]", "", valeur or "").upper()


def enregistrer_creation(demande):
    """Première ligne de l'historique et e-mail de réception."""
    HistoriqueStatut.objects.create(
        demande=demande,
        ancien_statut="",
        nouveau_statut=Statut.SOUMISE,
        auteur=demande.etudiant,
    )
    transaction.on_commit(lambda: notifications.notifier(demande))


@transaction.atomic
def changer_statut(demande, nouveau_statut, auteur, commentaire="", lieu=""):
    """Seul point d'entrée pour modifier le statut d'une demande.
    Vérifie la transition, enregistre l'historique, puis notifie l'étudiant
    une fois la transaction validée. Retourne la demande à jour."""
    demande = (
        Demande.objects.select_for_update()
        .select_related("type_document", "etudiant")
        .get(pk=demande.pk)
    )
    ancien = Statut(demande.statut)
    nouveau = Statut(nouveau_statut)
    if nouveau not in TRANSITIONS.get(ancien, ()):
        raise TransitionInterdite(
            f"Passage impossible de « {ancien.label} » à « {nouveau.label} »."
        )
    commentaire = (commentaire or "").strip()

    if nouveau == Statut.REJETEE:
        if not commentaire:
            raise TransitionInterdite("Un motif est obligatoire pour rejeter une demande.")
        demande.motif_rejet = commentaire
    if nouveau == Statut.PRETE_A_RETIRER:
        if not demande.code_retrait:
            demande.code_retrait = generer_code_unique()
        demande.lieu_retrait = (
            lieu
            or demande.lieu_retrait
            or f"Service {demande.type_document.get_service_display().lower()}"
        )

    demande.statut = nouveau
    demande.save()
    HistoriqueStatut.objects.create(
        demande=demande,
        ancien_statut=ancien,
        nouveau_statut=nouveau,
        auteur=auteur,
        commentaire=commentaire,
    )
    transaction.on_commit(lambda: notifications.notifier(demande, commentaire))
    return demande


@transaction.atomic
def redeposer(demande, auteur, quitus=None, lettre=None):
    """L'étudiant renvoie une pièce : la demande repasse en vérification."""
    if demande.statut != Statut.PIECES_A_CORRIGER:
        raise TransitionInterdite("Cette demande n'attend aucune correction.")
    if not quitus and not lettre:
        raise TransitionInterdite("Déposez au moins un fichier.")
    for categorie, fichier in (
        (PieceJointe.Categorie.QUITUS, quitus),
        (PieceJointe.Categorie.LETTRE, lettre),
    ):
        if fichier:
            PieceJointe.objects.create(
                demande=demande,
                categorie=categorie,
                fichier=fichier,
                nom_original=fichier.name[:255],
            )
    return changer_statut(
        demande, Statut.EN_VERIFICATION, auteur, "Nouvelle pièce déposée par l'étudiant."
    )