from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from catalogue.models import TypeDocument
from comptes.models import Utilisateur

from .models import STATUTS_FINAUX, Demande, HistoriqueStatut, Statut


def calculer(maintenant=None):
    """Chiffres du tableau de bord du super admin."""
    maintenant = maintenant or timezone.now()

    par_statut = dict(Demande.objects.order_by().values_list("statut").annotate(n=Count("pk")))
    statuts = [
        {"libelle": libelle, "nombre": par_statut.get(valeur, 0)}
        for valeur, libelle in Statut.choices
    ]

    services = []
    for valeur, libelle in TypeDocument.Service.choices:
        du_service = Demande.objects.filter(type_document__service=valeur)
        services.append(
            {
                "libelle": libelle,
                "total": du_service.count(),
                "en_cours": du_service.exclude(statut__in=STATUTS_FINAUX).count(),
                "en_retard": Demande.objects.en_retard(maintenant)
                .filter(type_document__service=valeur)
                .count(),
            }
        )

    documents = [
        {"nom": t.nom, "nombre": t.n}
        for t in TypeDocument.objects.annotate(n=Count("demandes")).order_by("-n", "nom")
    ]

    ecarts = [
        (date - creation).total_seconds()
        for date, creation in HistoriqueStatut.objects.filter(
            nouveau_statut=Statut.PRETE_A_RETIRER
        ).values_list("date", "demande__date_creation")
    ]
    delai = round(sum(ecarts) / len(ecarts) / 86400, 1) if ecarts else None

    return {
        "total": Demande.objects.count(),
        "en_cours": Demande.objects.exclude(statut__in=STATUTS_FINAUX).count(),
        "en_retard": Demande.objects.en_retard(maintenant).count(),
        "derniers_30_jours": Demande.objects.filter(
            date_creation__gte=maintenant - timedelta(days=30)
        ).count(),
        "comptes_a_valider": Utilisateur.objects.filter(
            role=Utilisateur.Role.ETUDIANT,
            statut_compte=Utilisateur.StatutCompte.EN_ATTENTE,
            email_verifie=True,
        ).count(),
        "delai_moyen_jours": delai,
        "statuts": statuts,
        "services": services,
        "documents": documents,
    }