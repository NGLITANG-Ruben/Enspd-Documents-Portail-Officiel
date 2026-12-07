from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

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