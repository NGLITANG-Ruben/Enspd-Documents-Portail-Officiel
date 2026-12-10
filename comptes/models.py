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
    email_verifie = models.BooleanField(default=False)
    preuve_inscription = models.FileField(upload_to="preuves/", blank=True)
    methode_validation = models.CharField(
        max_length=20, choices=MethodeValidation.choices, blank=True
    )
    score_correspondance = models.FloatField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.SUPER_ADMIN
        if self.role != self.Role.ETUDIANT:
            self.statut_compte = self.StatutCompte.VALIDE
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

class CodeOTP(models.Model):
    """Code à usage unique, stocké haché, valable quelques minutes."""

    utilisateur = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE, related_name="codes_otp"
    )
    code_hache = models.CharField(max_length=255)
    date_creation = models.DateTimeField(auto_now_add=True)
    expiration = models.DateTimeField()
    utilise = models.BooleanField(default=False)
    tentatives = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f"OTP de {self.utilisateur} ({self.date_creation:%d/%m/%Y %H:%M})"


class LimiteTentatives(models.Model):
    """Compteur d'échecs consécutifs avec blocage temporaire (connexion, code de retrait)."""

    cle = models.CharField(max_length=64, unique=True)  # empreinte SHA-256, jamais en clair
    echecs = models.PositiveSmallIntegerField(default=0)
    debut_fenetre = models.DateTimeField()
    bloque_jusqu_a = models.DateTimeField(null=True, blank=True)
  
    class Meta:
        verbose_name = "limite de tentatives"
        verbose_name_plural = "limites de tentatives"

    def __str__(self):
        return f"{self.cle[:8]}… ({self.echecs} échec(s))"