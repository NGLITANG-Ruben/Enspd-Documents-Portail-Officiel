from comptes.models import Utilisateur

from .models import Categorie

# Qui peut publier quoi. Pour changer une règle, on ne modifie que ce dictionnaire.
CATEGORIES_PAR_ROLE = {
    Utilisateur.Role.AGENT_SCOLARITE: (Categorie.RETRAIT,),
    Utilisateur.Role.AGENT_STAGES: (Categorie.STAGES, Categorie.RETRAIT),
    Utilisateur.Role.AGENT_AFFAIRES: (Categorie.OFFICIELLE, Categorie.CONCOURS),
}


def categories_autorisees(utilisateur):
    """Valeurs des catégories que l'utilisateur a le droit de publier et de gérer."""
    if utilisateur.role == Utilisateur.Role.SUPER_ADMIN:
        return tuple(Categorie.values)
    return tuple(c.value for c in CATEGORIES_PAR_ROLE.get(utilisateur.role, ()))


def peut_gerer(utilisateur, annonce):
    return annonce.categorie in categories_autorisees(utilisateur)