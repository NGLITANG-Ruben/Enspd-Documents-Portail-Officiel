import logging

from django.conf import settings
from django.core.mail import send_mail

from .models import Statut

logger = logging.getLogger(__name__)

SUJETS = {
    Statut.SOUMISE: "Demande reçue",
    Statut.EN_VERIFICATION: "Demande en cours de vérification",
    Statut.PIECES_A_CORRIGER: "Pièces à corriger",
    Statut.EN_ATTENTE_SIGNATURE: "Demande en attente de signature",
    Statut.PRETE_A_RETIRER: "Votre document est prêt",
    Statut.RETIREE: "Retrait enregistré",
    Statut.REJETEE: "Demande rejetée",
    Statut.ANNULEE: "Demande annulée",
}

TEXTES = {
    Statut.SOUMISE: (
        "Votre demande a bien été reçue. Elle sera examinée par le service {service}. "
        "Vous serez prévenu(e) à chaque étape."
    ),
    Statut.EN_VERIFICATION: "Votre demande est en cours de vérification par le service {service}.",
    Statut.PIECES_A_CORRIGER: (
        "Une pièce de votre demande est illisible ou manquante.{precision}"
        "Déposez-la de nouveau depuis la page de la demande."
    ),
    Statut.EN_ATTENTE_SIGNATURE: (
        "Vos pièces sont validées. Le document est en cours de cachet et de signature."
    ),
    Statut.PRETE_A_RETIRER: (
        "Votre document est prêt.\n"
        "Lieu de retrait : {lieu}\n"
        "Code de retrait : {code}\n"
        "Présentez ce code et une pièce d'identité au guichet. Aucun frais n'est demandé."
    ),
    Statut.RETIREE: "Le retrait de votre document a été enregistré. Merci.",
    Statut.REJETEE: "Votre demande n'a pas pu aboutir.\nMotif : {motif}",
    Statut.ANNULEE: "Votre demande a bien été annulée.",
}


def construire(demande, commentaire=""):
    """Retourne (sujet, corps) de l'e-mail correspondant au statut actuel."""
    statut = Statut(demande.statut)
    precision = f"\nPrécision de l'agent : {commentaire}\n" if commentaire else "\n"
    texte = TEXTES[statut].format(
        service=demande.type_document.get_service_display().lower(),
        lieu=demande.lieu_retrait,
        code=demande.code_retrait,
        motif=demande.motif_rejet,
        precision=precision,
    )
    etudiant = demande.etudiant
    corps = (
        f"Bonjour {etudiant.first_name or etudiant.username},\n\n"
        f"Demande {demande.numero_suivi} : {demande.type_document.nom} "
        f"({demande.get_periode_display()}, {demande.annee_academique}).\n\n"
        f"{texte}\n\n"
        f"Suivre la demande : {settings.SITE_URL}/demandes/{demande.pk}/\n\n"
        "ENSPD · Documents officiels"
    )
    return f"[ENSPD] {SUJETS[statut]} · {demande.numero_suivi}", corps


def notifier(demande, commentaire=""):
    """Envoie l'e-mail. Une panne d'envoi est journalisée et ne bloque jamais le travail."""
    try:
        sujet, corps = construire(demande, commentaire)
        send_mail(
            subject=sujet,
            message=corps,
            from_email=None,
            recipient_list=[demande.etudiant.email],
        )
    except Exception:
        logger.exception("Échec de l'envoi de la notification pour %s", demande.numero_suivi)

def construire_retard(demande, jours):
    """Sujet et corps de l'e-mail envoyé quand une demande n'avance plus."""
    etudiant = demande.etudiant
    service = demande.type_document.get_service_display().lower()
    corps = (
        f"Bonjour {etudiant.first_name or etudiant.username},\n\n"
        f"Demande {demande.numero_suivi} : {demande.type_document.nom} "
        f"({demande.get_periode_display()}, {demande.annee_academique}).\n\n"
        f"Votre demande n'a pas évolué depuis {jours} jours. "
        f"Elle a été signalée au service {service} comme étant en retard.\n"
        "Vous n'avez rien à faire : vous serez prévenu(e) dès qu'elle avancera. "
        "Si le document est urgent, présentez-vous au service avec votre numéro de suivi.\n\n"
        f"Suivre la demande : {settings.SITE_URL}/demandes/{demande.pk}/\n\n"
        "ENSPD · Documents officiels"
    )
    sujet = f"[ENSPD] Votre demande attend toujours une réponse · {demande.numero_suivi}"
    return sujet, corps


def notifier_retard(demande, jours):
    """Envoie l'e-mail de retard. Retourne True si l'envoi a réussi, False sinon."""
    try:
        sujet, corps = construire_retard(demande, jours)
        send_mail(
            subject=sujet,
            message=corps,
            from_email=None,
            recipient_list=[demande.etudiant.email],
        )
    except Exception:
        logger.exception("Échec de l'envoi de la relance pour %s", demande.numero_suivi)
        return False
    return True