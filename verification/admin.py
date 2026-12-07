from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import path

from .forms import ImportCSVForm
from .importation import importer
from .models import ReferenceEtudiant


@admin.register(ReferenceEtudiant)
class ReferenceEtudiantAdmin(admin.ModelAdmin):
    list_display = ("nom_affiche", "matricule", "promotion", "filiere", "source", "date_import")
    list_filter = ("source", "promotion")
    search_fields = ("nom_affiche", "matricule")
    change_list_template = "admin/verification/referenceetudiant/change_list.html"

    def get_urls(self):
        perso = [
            path(
                "importer/",
                self.admin_site.admin_view(self.importer_view),
                name="verification_referenceetudiant_importer",
            )
        ]
        return perso + super().get_urls()

    def importer_view(self, request):
        if not self.has_add_permission(request):
            raise PermissionDenied
        form = ImportCSVForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and form.is_valid():
            try:
                bilan = importer(form.cleaned_data["fichier"], form.cleaned_data["source"])
            except ValueError as erreur:
                messages.error(request, str(erreur))
            else:
                messages.success(
                    request,
                    f"{bilan['crees']} ajoutés, {bilan['mis_a_jour']} mis à jour, "
                    f"{bilan['ignores']} lignes ignorées.",
                )
                return redirect("admin:verification_referenceetudiant_changelist")
        contexte = {
            **self.admin_site.each_context(request),
            "form": form,
            "opts": self.model._meta,
            "title": "Importer une liste de référence",
        }
        return render(request, "admin/verification/importer.html", contexte)