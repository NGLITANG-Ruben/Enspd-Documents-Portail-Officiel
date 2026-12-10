from django.contrib import admin

from .models import Annonce


@admin.register(Annonce)
class AnnonceAdmin(admin.ModelAdmin):
    list_display = (
        "titre", "categorie", "auteur", "epinglee", "archivee", "nb_partages", "date_publication",
    )
    list_filter = ("categorie", "epinglee", "archivee")
    search_fields = ("titre", "contenu")
    readonly_fields = ("nb_partages", "date_publication")