import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import models, transaction
from django.db.models import F, Max, Q
from django.db.models.functions import Coalesce
from django.utils import timezone

from catalogue.models import TypeDocument


class Statut(models.TextChoices):
    SOUMISE = "soumise", "Soumise"
    EN_VERIFICATION = "en_verification", "En vérification"
    PIECES_A_CORRIGER = "pieces_a_corriger", "Pièces à corriger"
    EN_ATTENTE_SIGNATURE = "en_attente_signature", "En attente de signature"
    PRETE_A_RETIRER = "prete_a_retirer", "Prête à retirer"
    RETIREE = "retiree", "Retirée"
    REJETEE = "rejetee", "Rejetée"
    ANNULEE = "annulee", "Annulée"


STATUTS_FINAUX = (Statut.RETIREE, Statut.REJETEE, Statut.ANNULEE)

# Statuts où la demande attend une action du personnel (pas de l'étudiant).
STATUTS_ATTENTE_AGENT = (
    Statut.SOUMISE,
    Statut.EN_VERIFICATION,
    Statut.EN_ATTENTE_SIGNATURE,
)
DELAI_RELANCE_JOURS = 7


class Periode(models.TextChoices):
    SEMESTRE_1 = "semestre_1", "Semestre 1"
    SEMESTRE_2 = "semestre_2", "Semestre 2"
    ANNEE = "annee", "Année complète"
    FIN_CYCLE = "fin_cycle", "Fin de cycle"
    SUR_DEMANDE = "sur_demande", "Sur demande"


# Période imposée selon la périodicité du document (sauf les relevés, choisis par l'étudiant).
PERIODE_PAR_PERIODICITE = {
    "annee": Periode.ANNEE,
    "fin_cycle": Periode.FIN_CYCLE,
    "sur_demande": Periode.SUR_DEMANDE,
}

CLASSES_BADGE = {
    Statut.SOUMISE: "secondary",
    Statut.EN_VERIFICATION: "primary",
    Statut.PIECES_A_CORRIGER: "danger",
    Statut.EN_ATTENTE_SIGNATURE: "primary",
    Statut.PRETE_A_RETIRER: "success",
    Statut.RETIREE: "success",
    Statut.REJETEE: "danger",
    Statut.ANNULEE: "secondary",
}


def annees_academiques(nombre=15, aujourdhui=None):
    """Années académiques proposées, de la plus récente à la plus ancienne.
    L'année commence en septembre."""
    jour = aujourdhui or timezone.localdate()
    debut = jour.year if jour.month >= 9 else jour.year - 1
    return [f"{a}-{a + 1}" for a in range(debut, debut - nombre, -1)]


class DemandeQuerySet(models.QuerySet):
    def avec_activite(self):
        """Ajoute `derniere_activite` : date du dernier changement de statut
        (ou de création s'il n'y en a pas encore)."""
        if "derniere_activite" in self.query.annotations:
            return self
        return self.annotate(
            derniere_activite=Coalesce(
                Max("historique__date"),
                F("date_creation"),
                output_field=models.DateTimeField(),
            )
        )

    def en_retard(self, maintenant=None):
        """Demandes en attente du personnel, sans changement depuis 7 jours."""
        limite = (maintenant or timezone.now()) - timedelta(days=DELAI_RELANCE_JOURS)
        return self.avec_activite().filter(
            statut__in=STATUTS_ATTENTE_AGENT, derniere_activite__lte=limite
        )

class Demande(models.Model):
    numero_suivi = models.CharField(
        max_length=20, unique=True, null=True, blank=True, editable=False
    )
    etudiant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="demandes"
    )
    type_document = models.ForeignKey(
        TypeDocument, on_delete=models.PROTECT, related_name="demandes"
    )
    annee_academique = models.CharField("année académique", max_length=9)
    periode = models.CharField("période", max_length=20, choices=Periode.choices)
    motif = models.TextField(blank=True)
    statut = models.CharField(max_length=30, choices=Statut.choices, default=Statut.SOUMISE)
    motif_rejet = models.TextField(blank=True)
    code_retrait = models.CharField(max_length=12, blank=True)
    lieu_retrait = models.CharField(max_length=200, blank=True)
    date_relance = models.DateTimeField(null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    objects = DemandeQuerySet.as_manager()

    class Meta:
        ordering = ["-date_creation"]
        constraints = [
            # Une seule demande active par étudiant, document, année et période.
            models.UniqueConstraint(
                fields=["etudiant", "type_document", "annee_academique", "periode"],
                condition=~Q(statut__in=STATUTS_FINAUX),
                name="une_demande_active_par_document_et_periode",
            )
        ]

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if not self.numero_suivi:
                annee = timezone.localtime(self.date_creation).year
                self.numero_suivi = f"ENS-{annee}-{self.pk:05d}"
                super().save(update_fields=["numero_suivi"])

    @property
    def classe_badge(self):
        return CLASSES_BADGE.get(self.statut, "secondary")

    def __str__(self):
        return f"{self.numero_suivi} · {self.type_document}"


def chemin_piece(instance, nom_fichier):
    """Nom de stockage aléatoire : on ne garde jamais le nom choisi par l'utilisateur."""
    extension = Path(nom_fichier).suffix.lower()
    return f"pieces/{uuid.uuid4().hex}{extension}"


class PieceJointe(models.Model):
    class Categorie(models.TextChoices):
        QUITUS = "quitus", "Quitus et reçus de paiement"
        LETTRE = "lettre", "Lettre au directeur ou dossier complémentaire"

    demande = models.ForeignKey(Demande, on_delete=models.CASCADE, related_name="pieces")
    categorie = models.CharField(max_length=20, choices=Categorie.choices)
    fichier = models.FileField(upload_to=chemin_piece)
    nom_original = models.CharField(max_length=255, blank=True)
    date_depot = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_categorie_display()} · {self.demande.numero_suivi}"


class HistoriqueStatut(models.Model):
    """Une ligne par changement de statut : qui, quand, pourquoi."""

    demande = models.ForeignKey(Demande, on_delete=models.CASCADE, related_name="historique")
    ancien_statut = models.CharField(max_length=30, choices=Statut.choices, blank=True)
    nouveau_statut = models.CharField(max_length=30, choices=Statut.choices)
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    commentaire = models.TextField(blank=True)
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "pk"]
        verbose_name = "historique de statut"
        verbose_name_plural = "historiques de statuts"

    def __str__(self):
        return f"{self.demande.numero_suivi} : {self.ancien_statut or '-'} vers {self.nouveau_statut}"