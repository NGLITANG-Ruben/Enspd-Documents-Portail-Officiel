from django.contrib import admin

from .models import TypeDocument


@admin.register(TypeDocument)
class TypeDocumentAdmin(admin.ModelAdmin):
    list_display = ("nom", "service", "periodicite", "delai_jours", "disponible", "ordre")
    list_display_links = ("nom",)
    list_editable = ("delai_jours", "disponible", "ordre")
    list_filter = ("service", "periodicite", "disponible")
    search_fields = ("nom",)