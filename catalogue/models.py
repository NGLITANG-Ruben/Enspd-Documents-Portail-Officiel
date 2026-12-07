from django.db import models


class TypeDocument(models.Model):
    """Document que l'ENSPD délivre et que l'étudiant peut demander."""

    class Periodicite(models.TextChoices):
        SEMESTRE = "semestre", "Par semestre"
        ANNEE = "annee", "Par année"
        FIN_CYCLE = "fin_cycle", "Fin de cycle"
        SUR_DEMANDE = "sur_demande", "Sur demande"

    class Service(models.TextChoices):
        SCOLARITE = "scolarite", "Scolarité"
        STAGES = "stages", "Stages"

    nom = models.CharField(max_length=150, unique=True)
    periodicite = models.CharField("périodicité", max_length=20, choices=Periodicite.choices)
    service = models.CharField(
        "service qui traite", max_length=20, choices=Service.choices
    )
    delai_jours = models.PositiveSmallIntegerField("délai moyen (jours)", default=5)
    pieces_requises = models.TextField("pièces à fournir", blank=True)
    disponible = models.BooleanField(
        default=True, help_text="Décochez si ce document n'est pas délivré actuellement."
    )
    ordre = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "type de document"
        verbose_name_plural = "types de documents"
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom