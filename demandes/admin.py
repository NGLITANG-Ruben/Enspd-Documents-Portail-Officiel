from django.contrib import admin

from .models import Demande, PieceJointe


class PieceJointeInline(admin.TabularInline):
    model = PieceJointe
    extra = 0
    can_delete = False
    fields = ("categorie", "nom_original", "date_depot")
    readonly_fields = ("categorie", "nom_original", "date_depot")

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
    readonly_fields = ("numero_suivi", "date_creation", "date_modification")
    inlines = [PieceJointeInline]