from django.db import models

from comptes.outils import normaliser_matricule

from .outils import normaliser_nom


class ReferenceEtudiant(models.Model):
    """Ligne d'une liste officielle (concours, inscriptions) servant de base de comparaison."""

    nom_affiche = models.CharField("nom", max_length=255)
    nom_normalise = models.CharField(max_length=255, editable=False)
    matricule = models.CharField(max_length=20, unique=True)
    promotion = models.CharField(max_length=50, blank=True)
    filiere = models.CharField("filière", max_length=100, blank=True)
    source = models.CharField(max_length=100)
    date_import = models.DateField(auto_now_add=True)

    class Meta:
        verbose_name = "référence étudiant"
        verbose_name_plural = "références étudiants"
        ordering = ["nom_affiche"]

    def save(self, *args, **kwargs):
        self.nom_normalise = normaliser_nom(self.nom_affiche)
        self.matricule = normaliser_matricule(self.matricule)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nom_affiche} ({self.matricule})"