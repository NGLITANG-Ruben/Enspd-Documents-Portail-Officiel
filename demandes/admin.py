from django.contrib import admin

from .models import Demande, HistoriqueStatut, PieceJointe


class PieceJointeInline(admin.TabularInline):
    model = PieceJointe
    extra = 0
    can_delete = False
    fields = ("categorie", "nom_original", "date_depot")
    readonly_fields = ("categorie", "nom_original", "date_depot")

    def has_add_permission(self, request, obj=None):
        return False


class HistoriqueInline(admin.TabularInline):
    model = HistoriqueStatut
    extra = 0
    can_delete = False
    fields = ("date", "ancien_statut", "nouveau_statut", "auteur", "commentaire")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Demande)
class DemandeAdmin(admin.ModelAdmin):
    list_display = (
        "numero_suivi", "etudiant", "type_document", "annee_academique",
        "periode", "statut", "date_creation",
    )
    list_filter = ("statut", "type_document", "annee_academique")
    search_fields = ("numero_suivi", "etudiant__username", "etudiant__last_name")
    # Le statut ne se modifie plus à la main : il passe par changer_statut,
    # qui garantit l'historique et la notification.
    readonly_fields = (
        "numero_suivi", "statut", "motif_rejet", "code_retrait", "lieu_retrait",
        "date_relance", "date_creation", "date_modification",
    )
    inlines = [PieceJointeInline, HistoriqueInline]