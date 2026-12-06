import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.utils import timezone

from .models import CodeOTP

DUREE_VALIDITE = timedelta(minutes=10)
DELAI_RENVOI = timedelta(seconds=60)
MAX_TENTATIVES = 5


class EnvoyeurEmail:
    def envoyer(self, utilisateur, code):
        send_mail(
            subject="Votre code de vérification ENSPD",
            message=(
                f"Bonjour {utilisateur.first_name},\n\n"
                f"Votre code de vérification est : {code}\n"
                "Il est valable 10 minutes.\n\n"
                "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
            ),
            from_email=None,
            recipient_list=[utilisateur.email],
        )


# Pattern Strategy : pour ajouter les SMS, on écrira un envoyeur de plus ici.
ENVOYEURS = {"email": EnvoyeurEmail()}


def creer_et_envoyer(utilisateur):
    """Invalide les anciens codes, en crée un nouveau et l'envoie."""
    CodeOTP.objects.filter(utilisateur=utilisateur, utilise=False).update(utilise=True)
    code = f"{secrets.randbelow(1_000_000):06d}"
    CodeOTP.objects.create(
        utilisateur=utilisateur,
        code_hache=make_password(code),
        expiration=timezone.now() + DUREE_VALIDITE,
    )
    ENVOYEURS[settings.OTP_CANAL].envoyer(utilisateur, code)


def verifier(utilisateur, code):
    """Retourne (True, "") si le code est bon, sinon (False, message d'erreur)."""
    otp = (
        CodeOTP.objects.filter(utilisateur=utilisateur, utilise=False)
        .order_by("-date_creation")
        .first()
    )
    if otp is None or otp.expiration < timezone.now():
        return False, "Ce code a expiré. Demandez-en un nouveau."
    if otp.tentatives >= MAX_TENTATIVES:
        return False, "Trop d'essais. Demandez un nouveau code."
    if not check_password(code, otp.code_hache):
        otp.tentatives += 1
        otp.save(update_fields=["tentatives"])
        return False, "Code incorrect."
    otp.utilise = True
    otp.save(update_fields=["utilise"])
    return True, ""


def peut_renvoyer(utilisateur):
    """Au moins une minute entre deux envois, pour éviter le harcèlement par e-mail."""
    dernier = (
        CodeOTP.objects.filter(utilisateur=utilisateur).order_by("-date_creation").first()
    )
    return dernier is None or timezone.now() - dernier.date_creation >= DELAI_RENVOI