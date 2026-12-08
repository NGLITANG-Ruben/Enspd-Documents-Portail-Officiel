from django.conf import settings
from django.db import models
from django.db.models import Count, Exists, OuterRef


class Categorie(models.TextChoices):
    OFFICIELLE = "officielle", "Annonce officielle"
    RETRAIT = "retrait", "Retrait et signature"
    STAGES = "stages", "Stages"
    CONCOURS = "concours", "Résultats de concours"


# Ordre d'affichage : épinglées d'abord, puis les plus récentes.
ORDRE = ("-epinglee", "-date_publication", "-pk")


class AnnonceQuerySet(models.QuerySet):
    def actives(self):
        return self.filter(archivee=False)

    def archivees(self):
        return self.filter(archivee=True)

    def pour(self, utilisateur):
        """Ajoute le nombre de « J'aime » et indique si `utilisateur` a déjà aimé."""
        # order_by est indispensable : avec un comptage, Django ignore Meta.ordering.
        return (
            self.select_related("auteur")
            .annotate(
                nb_likes=Count("likes", distinct=True),
                aime=Exists(
                    Like.objects.filter(annonce=OuterRef("pk"), utilisateur=utilisateur)
                ),
            )
            .order_by(*ORDRE)
        )


class Annonce(models.Model):
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="annonces",
    )
    titre = models.CharField(max_length=150)
    contenu = models.TextField(max_length=5000)
    categorie = models.CharField("catégorie", max_length=20, choices=Categorie.choices)
    service = models.CharField("service concerné", max_length=100, blank=True)
    lieu = models.CharField(max_length=100, blank=True, help_text="Exemple : Porte 12")
    epinglee = models.BooleanField("épinglée", default=False)
    archivee = models.BooleanField("archivée", default=False)
    nb_partages = models.PositiveIntegerField("liens copiés", default=0, editable=False)
    date_publication = models.DateTimeField(auto_now_add=True)

    objects = AnnonceQuerySet.as_manager()

    class Meta:
        ordering = list(ORDRE)

    def save(self, *args, **kwargs):
        # Une annonce archivée n'est plus mise en avant.
        if self.archivee:
            self.epinglee = False
        super().save(*args, **kwargs)

    def __str__(self):
        return self.titre


class Like(models.Model):
    annonce = models.ForeignKey(Annonce, on_delete=models.CASCADE, related_name="likes")
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["annonce", "utilisateur"],
                name="un_like_par_utilisateur_et_annonce",
            )
        ]