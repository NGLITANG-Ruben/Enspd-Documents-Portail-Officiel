from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from demandes.validateurs import valider_piece
from .models import Utilisateur
from .outils import EXEMPLE_MATRICULE, matricule_valide, normaliser_matricule

EXTENSIONS_AUTORISEES = (".pdf", ".jpg", ".jpeg", ".png")
TAILLE_MAX = 5 * 1024 * 1024  # 5 Mo


class StyleBootstrapMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in self.fields.values():
            champ.widget.attrs.setdefault("class", "form-control")


class InscriptionForm(StyleBootstrapMixin, forms.ModelForm):
    password1 = forms.CharField(
        label="Mot de passe", widget=forms.PasswordInput, strip=False
    )
    password2 = forms.CharField(
        label="Confirmer le mot de passe", widget=forms.PasswordInput, strip=False
    )

    class Meta:
        model = Utilisateur
        fields = [
            "last_name",
            "first_name",
            "email",
            "matricule",
            "niveau_promotion",
            "preuve_inscription",
        ]
        labels = {
            "last_name": "Nom",
            "first_name": "Prénom",
            "email": "Adresse e-mail",
            "matricule": "Matricule",
            "niveau_promotion": "Niveau ou promotion",
            "preuve_inscription": "Preuve d'inscription (carte, relevé ou attestation)",
        }
        error_messages = {
            "matricule": {"unique": "Un compte existe déjà pour ce matricule."},
            "email": {"unique": "Un compte existe déjà avec cette adresse e-mail."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("last_name", "first_name", "matricule", "niveau_promotion", "preuve_inscription"):
            self.fields[nom].required = True
        self.fields["matricule"].widget.attrs["placeholder"] = f"Exemple : {EXEMPLE_MATRICULE}"


    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

     
    def clean_matricule(self):
        matricule = normaliser_matricule(self.cleaned_data["matricule"])
        if not matricule_valide(matricule):
            raise ValidationError(
                "Le matricule comporte 8 caractères : l'année d'entrée sur 2 chiffres, "
                f"la lettre G, puis 5 chiffres (exemple : {EXEMPLE_MATRICULE})."
            )
        return matricule

    def clean_preuve_inscription(self):
        return valider_piece(self.cleaned_data["preuve_inscription"])

    def clean(self):
        donnees = super().clean()
        p1, p2 = donnees.get("password1"), donnees.get("password2")
        if p1 and p2:
            if p1 != p2:
                self.add_error("password2", "Les deux mots de passe ne correspondent pas.")
            else:
                try:
                    validate_password(p1, self.instance)
                except ValidationError as erreur:
                    self.add_error("password1", erreur)
        return donnees

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        utilisateur.username = utilisateur.matricule
        utilisateur.set_password(self.cleaned_data["password1"])
        utilisateur.role = Utilisateur.Role.ETUDIANT
        utilisateur.statut_compte = Utilisateur.StatutCompte.EN_ATTENTE
        if commit:
            utilisateur.save()
        return utilisateur


class ConnexionForm(StyleBootstrapMixin, forms.Form):
    identifiant = forms.CharField(label="Matricule ou nom d'utilisateur", max_length=150)
    mot_de_passe = forms.CharField(label="Mot de passe", widget=forms.PasswordInput)


class CodeForm(StyleBootstrapMixin, forms.Form):
    code = forms.CharField(
        label="Code à 6 chiffres",
        min_length=6,
        max_length=6,
        widget=forms.TextInput(
            attrs={"inputmode": "numeric", "autocomplete": "one-time-code"}
        ),
    )

    def clean_code(self):
        code = self.cleaned_data["code"].strip()
        if not code.isdigit():
            raise ValidationError("Le code ne contient que des chiffres.")
        return code