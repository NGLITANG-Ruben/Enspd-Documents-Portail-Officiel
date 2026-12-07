from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction

from catalogue.models import TypeDocument
from comptes.forms import StyleBootstrapMixin

from .models import (
    PERIODE_PAR_PERIODICITE, STATUTS_FINAUX, Demande, Periode, PieceJointe,
    annees_academiques,
)
from .validateurs import valider_piece
from .services import LONGUEUR_CODE, enregistrer_creation, normaliser_code

SELECT = {"class": "form-select"}


class DemandeForm(StyleBootstrapMixin, forms.Form):
    type_document = forms.ModelChoiceField(
        label="Document",
        queryset=TypeDocument.objects.none(),
        empty_label="Choisir un document",
        widget=forms.Select(attrs=SELECT),
    )
    annee_academique = forms.ChoiceField(
        label="Année académique", widget=forms.Select(attrs=SELECT)
    )
    periode = forms.ChoiceField(
        label="Semestre (pour les relevés de notes uniquement)",
        required=False,
        choices=[
            ("", "---------"),
            (Periode.SEMESTRE_1.value, Periode.SEMESTRE_1.label),
            (Periode.SEMESTRE_2.value, Periode.SEMESTRE_2.label),
        ],
        widget=forms.Select(attrs=SELECT),
    )
    motif = forms.CharField(
        label="Motif de la demande", widget=forms.Textarea(attrs={"rows": 2})
    )
    quitus = forms.FileField(
        label="Quitus et reçus de paiement (copie certifiée par l'ENSPD)",
        help_text="PDF, JPG ou PNG, 5 Mo maximum. Obligatoire.",
    )
    lettre = forms.FileField(
        label="Lettre adressée au directeur ou dossier complémentaire",
        required=False,
        help_text=(
            "À joindre si le document est introuvable, si votre demande est spéciale "
            "ou si le service le demande. Facultatif."
        ),
    )

    def __init__(self, *args, etudiant, **kwargs):
        super().__init__(*args, **kwargs)
        self.etudiant = etudiant
        self.fields["type_document"].queryset = TypeDocument.objects.filter(disponible=True)
        self.fields["annee_academique"].choices = [(a, a) for a in annees_academiques()]

    def clean_quitus(self):
        return valider_piece(self.cleaned_data["quitus"])

    def clean_lettre(self):
        fichier = self.cleaned_data.get("lettre")
        return valider_piece(fichier) if fichier else fichier

    def clean(self):
        donnees = super().clean()
        type_doc = donnees.get("type_document")
        annee = donnees.get("annee_academique")
        if not type_doc or not annee:
            return donnees
        if type_doc.periodicite == TypeDocument.Periodicite.SEMESTRE:
            periode = donnees.get("periode")
            if periode not in (Periode.SEMESTRE_1, Periode.SEMESTRE_2):
                self.add_error("periode", "Choisissez le semestre concerné.")
                return donnees
        else:
            periode = PERIODE_PAR_PERIODICITE[type_doc.periodicite]
        donnees["periode"] = periode
        deja = (
            Demande.objects.filter(
                etudiant=self.etudiant,
                type_document=type_doc,
                annee_academique=annee,
                periode=periode,
            )
            .exclude(statut__in=STATUTS_FINAUX)
            .exists()
        )
        if deja:
            raise ValidationError(
                "Vous avez déjà une demande en cours pour ce document et cette période."
            )
        return donnees

    @transaction.atomic
    def enregistrer(self):
        d = self.cleaned_data
        demande = Demande.objects.create(
            etudiant=self.etudiant,
            type_document=d["type_document"],
            annee_academique=d["annee_academique"],
            periode=d["periode"],
            motif=d["motif"],
        )
        for categorie, champ in (
            (PieceJointe.Categorie.QUITUS, "quitus"),
            (PieceJointe.Categorie.LETTRE, "lettre"),
        ):
            fichier = d.get(champ)
            if fichier:
                PieceJointe.objects.create(
                    demande=demande,
                    categorie=categorie,
                    fichier=fichier,
                    nom_original=fichier.name[:255],
                )
        enregistrer_creation(demande)
        return demande

class RedepotForm(StyleBootstrapMixin, forms.Form):
    quitus = forms.FileField(
        label="Nouveau quitus ou reçu de paiement",
        required=False,
        help_text="PDF, JPG ou PNG, 5 Mo maximum.",
    )
    lettre = forms.FileField(
        label="Nouvelle lettre ou dossier complémentaire",
        required=False,
        help_text="PDF, JPG ou PNG, 5 Mo maximum.",
    )

    def clean_quitus(self):
        fichier = self.cleaned_data.get("quitus")
        return valider_piece(fichier) if fichier else fichier

    def clean_lettre(self):
        fichier = self.cleaned_data.get("lettre")
        return valider_piece(fichier) if fichier else fichier

    def clean(self):
        donnees = super().clean()
        if not self.errors and not donnees.get("quitus") and not donnees.get("lettre"):
            raise ValidationError("Déposez au moins un fichier.")
        return donnees


class CodeRetraitForm(StyleBootstrapMixin, forms.Form):
    code = forms.CharField(label="Code de retrait remis par l'étudiant", max_length=20)

    def clean_code(self):
        code = normaliser_code(self.cleaned_data["code"])
        if len(code) != LONGUEUR_CODE:
            raise ValidationError(f"Le code comporte {LONGUEUR_CODE} caractères.")
        return code