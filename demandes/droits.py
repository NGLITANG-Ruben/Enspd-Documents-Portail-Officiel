from comptes.models import Utilisateur

from .models import Demande

SERVICE_PAR_ROLE = {
    Utilisateur.Role.AGENT_SCOLARITE: "scolarite",
    Utilisateur.Role.AGENT_STAGES: "stages",
}


def peut_consulter(utilisateur, demande):
    """Le propriétaire, l'agent du service concerné et le super admin."""
    if utilisateur.role == Utilisateur.Role.SUPER_ADMIN:
        return True
    if utilisateur.role == Utilisateur.Role.ETUDIANT:
        return demande.etudiant_id == utilisateur.pk
    service = SERVICE_PAR_ROLE.get(utilisateur.role)
    return service is not None and demande.type_document.service == service


def peut_traiter(utilisateur, demande):
    """Traiter = consulter sans être étudiant (agent du service ou super admin)."""
    return utilisateur.role != Utilisateur.Role.ETUDIANT and peut_consulter(
        utilisateur, demande
    )


def demandes_visibles(utilisateur):
    """Les demandes qu'un membre du personnel a le droit de voir et de traiter."""
    if utilisateur.role == Utilisateur.Role.SUPER_ADMIN:
        return Demande.objects.all()
    service = SERVICE_PAR_ROLE.get(utilisateur.role)
    if service is None:
        return Demande.objects.none()
    return Demande.objects.filter(type_document__service=service)