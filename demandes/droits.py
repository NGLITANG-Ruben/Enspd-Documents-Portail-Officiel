from comptes.models import Utilisateur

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