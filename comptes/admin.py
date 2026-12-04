from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "Portail ENSPD",
            {
                "fields": (
                    "matricule",
                    "role",
                    "statut_compte",
                    "niveau_promotion",
                    "preuve_inscription",
                    "methode_validation",
                    "score_correspondance",
                )
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Portail ENSPD", {"fields": ("email", "matricule", "role")}),
    )
    list_display = ("username", "email", "matricule", "role", "statut_compte")
    list_filter = ("role", "statut_compte")
    search_fields = ("username", "email", "matricule", "last_name")