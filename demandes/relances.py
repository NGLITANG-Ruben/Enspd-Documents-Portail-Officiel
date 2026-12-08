from django.db.models import Q
from django.utils import timezone

from . import notifications
from .models import Demande


def envoyer_relances(maintenant=None, simulation=False):
    """Prévient l'étudiant dont la demande attend le personnel depuis 7 jours.

    Une relance par période d'inactivité : elle n'est renvoyée que si le statut a
    changé depuis la dernière. Retourne un bilan {"envoyees", "echecs", "simulees"}.
    """
    maintenant = maintenant or timezone.now()
    bilan = {"envoyees": 0, "echecs": 0, "simulees": 0}
    candidates = (
        Demande.objects.en_retard(maintenant)
        .filter(etudiant__is_active=True)
        .select_related("type_document", "etudiant")
        .order_by("derniere_activite", "pk")
    )
    for demande in list(candidates):
        ancienne = demande.date_relance
        if ancienne is not None and ancienne >= demande.derniere_activite:
            continue  # déjà prévenu pour cette période d'attente
        if simulation:
            bilan["simulees"] += 1
            continue
        # On « réserve » la relance avant l'envoi : si deux exécutions se chevauchent,
        # une seule peut réussir cette mise à jour, donc une seule envoie l'e-mail.
        filtre = Q(date_relance=ancienne) if ancienne is not None else Q(date_relance__isnull=True)
        if not Demande.objects.filter(filtre, pk=demande.pk).update(date_relance=maintenant):
            continue
        jours = (maintenant - demande.derniere_activite).days
        if notifications.notifier_retard(demande, jours):
            bilan["envoyees"] += 1
        else:
            # L'envoi a échoué : on libère la réservation pour réessayer à la prochaine exécution.
            Demande.objects.filter(pk=demande.pk).update(date_relance=ancienne)
            bilan["echecs"] += 1
    return bilan