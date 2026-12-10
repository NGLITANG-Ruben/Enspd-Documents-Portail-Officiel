from django import forms

from comptes.forms import StyleBootstrapMixin

from .droits import categories_autorisees
from .models import Annonce, Categorie


class AnnonceForm(StyleBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Annonce
        fields = ["titre", "categorie", "service", "lieu", "contenu", "epinglee"]
        widgets = {
            "categorie": forms.Select(attrs={"class": "form-select"}),
            "contenu": forms.Textarea(attrs={"rows": 6}),
            "epinglee": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, utilisateur, **kwargs):
        super().__init__(*args, **kwargs)
        autorisees = categories_autorisees(utilisateur)
        self.fields["categorie"].choices = [
            (valeur, libelle) for valeur, libelle in Categorie.choices if valeur in autorisees
        ]