from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .models import Utilisateur


def role_requis(*roles):
    """Réserve une vue aux rôles indiqués. Le super admin passe toujours.
    Visiteur non connecté : renvoyé vers la connexion. Mauvais rôle : erreur 403."""

    def decorateur(vue):
        @wraps(vue)
        def enveloppe(request, *args, **kwargs):
            utilisateur = request.user
            if not utilisateur.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if (
                utilisateur.role != Utilisateur.Role.SUPER_ADMIN
                and utilisateur.role not in roles
            ):
                raise PermissionDenied
            return vue(request, *args, **kwargs)

        return enveloppe

    return decorateur


def etudiant_valide_requis(vue):
    """Réserve une vue aux étudiants dont le compte a été validé."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        utilisateur = request.user
        if not utilisateur.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if utilisateur.role != Utilisateur.Role.ETUDIANT:
            raise PermissionDenied
        if utilisateur.statut_compte != Utilisateur.StatutCompte.VALIDE:
            messages.warning(
                request, "Votre compte doit être validé avant de faire une demande."
            )
            return redirect("espace")
        return vue(request, *args, **kwargs)

    return enveloppe


def compte_valide_requis(vue):
    """Réserve une vue aux comptes validés, quel que soit le rôle."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        utilisateur = request.user
        if not utilisateur.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if utilisateur.statut_compte != Utilisateur.StatutCompte.VALIDE:
            messages.warning(
                request, "Votre compte doit être validé avant d'accéder à cette page."
            )
            return redirect("espace")
        return vue(request, *args, **kwargs)

    return enveloppe