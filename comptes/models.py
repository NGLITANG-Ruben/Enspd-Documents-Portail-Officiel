from django.contrib.auth.models import AbstractUser
from django.db import models


class Utilisateur(AbstractUser):
    """Compte du portail : étudiant, agent ou super admin."""

    class Role(models.TextChoices):
        ETUDIANT = "etudiant", "Étudiant"
        AGENT_SCOLARITE = "agent_scolarite", "Agent scolarité"
        AGENT_STAGES = "agent_stages", "Agent stages"
        AGENT_AFFAIRES = "agent_affaires", "Agent affaires académiques"
        SUPER_ADMIN = "super_admin", "Super admin"

    class StatutCompte(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de validation"
        VALIDE = "valide", "Validé"
        REFUSE = "refuse", "Refusé"

    class MethodeValidation(models.TextChoices):
        AUTOMATIQUE = "automatique", "Automatique"
        MANUELLE = "manuelle", "Manuelle"

    email = models.EmailField("adresse e-mail", unique=True)
    matricule = models.CharField(max_length=20, unique=True, null=True, blank=True)
    role = models.CharField(
        max_length=20, choices=Role.choices, default=Role.ETUDIANT
    )
    statut_compte = models.CharField(
        max_length=20, choices=StatutCompte.choices, default=StatutCompte.EN_ATTENTE
    )
    niveau_promotion = models.CharField(max_length=50, blank=True)
    preuve_inscription = models.FileField(upload_to="preuves/", blank=True)
    methode_validation = models.CharField(
        max_length=20, choices=MethodeValidation.choices, blank=True
    )
    score_correspondance = models.FloatField(null=True, blank=True)

    def save(self, *args, **kwargs):
        # Un super utilisateur Django est toujours un super admin validé.
        if self.is_superuser:
            self.role = self.Role.SUPER_ADMIN
            self.statut_compte = self.StatutCompte.VALIDE
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"