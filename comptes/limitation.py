import hashlib
import math

from django.db import transaction
from django.utils import timezone

from .models import LimiteTentatives


def _cle(brut):
    """Empreinte de la clé : longueur fixe, et aucun identifiant en clair en base."""
    return hashlib.sha256(brut.encode("utf-8")).hexdigest()


def est_bloque(cle, maintenant=None):
    maintenant = maintenant or timezone.now()
    return LimiteTentatives.objects.filter(
        cle=_cle(cle), bloque_jusqu_a__gt=maintenant
    ).exists()


def minutes_restantes(cle, maintenant=None):
    maintenant = maintenant or timezone.now()
    ligne = LimiteTentatives.objects.filter(
        cle=_cle(cle), bloque_jusqu_a__gt=maintenant
    ).first()
    if ligne is None:
        return 0
    return max(1, math.ceil((ligne.bloque_jusqu_a - maintenant).total_seconds() / 60))


@transaction.atomic
def enregistrer_echec(cle, maximum, fenetre, blocage, maintenant=None):
    """Compte un échec. Au `maximum` d'échecs dans la `fenetre`, bloque pendant `blocage`."""
    maintenant = maintenant or timezone.now()
    ligne, _ = LimiteTentatives.objects.select_for_update().get_or_create(
        cle=_cle(cle), defaults={"debut_fenetre": maintenant}
    )
    if ligne.bloque_jusqu_a and ligne.bloque_jusqu_a > maintenant:
        return ligne  # déjà bloqué : les essais suivants ne prolongent pas le blocage
    if ligne.bloque_jusqu_a or maintenant - ligne.debut_fenetre > fenetre:
        ligne.echecs = 0
        ligne.debut_fenetre = maintenant
        ligne.bloque_jusqu_a = None
    ligne.echecs += 1
    if ligne.echecs >= maximum:
        ligne.bloque_jusqu_a = maintenant + blocage
    ligne.save()
    return ligne


def reinitialiser(cle):
    LimiteTentatives.objects.filter(cle=_cle(cle)).delete()