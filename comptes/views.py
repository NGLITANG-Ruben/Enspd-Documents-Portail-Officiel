from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from datetime import timedelta

from . import limitation, otp
from .forms import CodeForm, ConnexionForm, InscriptionForm
from .models import Utilisateur
from .outils import normaliser_matricule

from verification.services import verifier_inscription


BACKEND = "django.contrib.auth.backends.ModelBackend"


def accueil(request):
    return render(request, "comptes/accueil.html")


def _demarrer_otp(request, utilisateur):
    otp.creer_et_envoyer(utilisateur)
    request.session["otp_user_id"] = utilisateur.pk
    return redirect("saisie_code")


def _utilisateur_en_attente_de_code(request):
    identifiant = request.session.get("otp_user_id")
    if identifiant is None:
        return None
    return Utilisateur.objects.filter(pk=identifiant, is_active=True).first()


def inscription(request):
    if request.user.is_authenticated:
        return redirect("espace")
    form = InscriptionForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        utilisateur = form.save()
        messages.success(
            request,
            "Compte créé. Un code de vérification a été envoyé à votre adresse e-mail.",
        )
        return _demarrer_otp(request, utilisateur)
    return render(request, "comptes/inscription.html", {"form": form})


def _trouver_utilisateur(identifiant):
    for candidat in (identifiant, normaliser_matricule(identifiant)):
        utilisateur = Utilisateur.objects.filter(username=candidat).first()
        if utilisateur:
            return utilisateur
    return None


LIMITE_CONNEXION = {
    "maximum": 5,
    "fenetre": timedelta(minutes=15),
    "blocage": timedelta(minutes=15),
}


def _adresse_ip(request):
    return request.META.get("REMOTE_ADDR", "inconnue")


def connexion(request):
    if request.user.is_authenticated:
        return redirect("espace")
    form = ConnexionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        identifiant = form.cleaned_data["identifiant"].strip()
        cle = f"connexion:{normaliser_matricule(identifiant)}:{_adresse_ip(request)}"
        if limitation.est_bloque(cle):
            messages.error(
                request,
                f"Trop de tentatives. Réessayez dans {limitation.minutes_restantes(cle)} minute(s).",
            )
            return render(request, "comptes/connexion.html", {"form": form})
        utilisateur = _trouver_utilisateur(identifiant)
        mot_de_passe = form.cleaned_data["mot_de_passe"]
        if utilisateur and utilisateur.is_active and utilisateur.check_password(mot_de_passe):
            limitation.reinitialiser(cle)
            return _demarrer_otp(request, utilisateur)
        limitation.enregistrer_echec(cle, **LIMITE_CONNEXION)
        messages.error(request, "Identifiant ou mot de passe incorrect.")
    return render(request, "comptes/connexion.html", {"form": form})

def saisie_code(request):
    utilisateur = _utilisateur_en_attente_de_code(request)
    if utilisateur is None:
        return redirect("connexion")
    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ok, message = otp.verifier(utilisateur, form.cleaned_data["code"])
        if ok:
            if not utilisateur.email_verifie:
                utilisateur.email_verifie = True
                utilisateur.save(update_fields=["email_verifie"])
                if utilisateur.role == Utilisateur.Role.ETUDIANT:
                    resultat = verifier_inscription(utilisateur)
                    if resultat.decision == "auto":
                        messages.success(request, "Votre compte a été validé automatiquement.")
                    else:
                        messages.info(
                            request,
                            "Votre compte sera contrôlé par un agent de la scolarité.",
                        )
            request.session.pop("otp_user_id", None)
            login(request, utilisateur, backend=BACKEND)
            return redirect("espace")
        messages.error(request, message)
    return render(
        request, "comptes/saisie_code.html", {"form": form, "email": utilisateur.email}
    )

@require_POST
def renvoi_code(request):
    utilisateur = _utilisateur_en_attente_de_code(request)
    if utilisateur is None:
        return redirect("connexion")
    if otp.peut_renvoyer(utilisateur):
        otp.creer_et_envoyer(utilisateur)
        messages.info(request, "Un nouveau code vient d'être envoyé.")
    else:
        messages.warning(request, "Patientez une minute avant de demander un nouveau code.")
    return redirect("saisie_code")


@require_POST
def deconnexion(request):
    logout(request)
    return redirect("accueil")


@login_required
def espace(request):
    return render(request, "comptes/espace.html")