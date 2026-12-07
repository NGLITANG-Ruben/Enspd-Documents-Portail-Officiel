from comptes.models import Utilisateur

from . import moteur


def verifier_inscription(utilisateur):
    """Compare l'inscrit aux listes. Valide le compte si la correspondance est forte."""
    resultat = moteur.evaluer(
        utilisateur.get_full_name(), utilisateur.matricule, utilisateur.niveau_promotion
    )
    utilisateur.score_correspondance = resultat.score
    champs = ["score_correspondance"]
    if resultat.decision == moteur.AUTO:
        utilisateur.statut_compte = Utilisateur.StatutCompte.VALIDE
        utilisateur.methode_validation = Utilisateur.MethodeValidation.AUTOMATIQUE
        champs += ["statut_compte", "methode_validation"]
    utilisateur.save(update_fields=champs)
    return resultat