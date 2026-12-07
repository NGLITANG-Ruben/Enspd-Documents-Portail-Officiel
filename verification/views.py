from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import BadRequest, PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comptes.models import Utilisateur

from . import moteur

ROLES_AUTORISES = (Utilisateur.Role.AGENT_SCOLARITE, Utilisateur.Role.SUPER_ADMIN)


def _controler_acces(request):
    if request.user.role not in ROLES_AUTORISES:
        raise PermissionDenied


@login_required
def inscriptions_en_attente(request):
    _controler_acces(request)
    comptes = Utilisateur.objects.filter(
        role=Utilisateur.Role.ETUDIANT,
        statut_compte=Utilisateur.StatutCompte.EN_ATTENTE,
        email_verifie=True,
    ).order_by("date_joined")
    elements = [
        {
            "utilisateur": c,
            "resultat": moteur.evaluer(c.get_full_name(), c.matricule, c.niveau_promotion),
        }
        for c in comptes
    ]
    return render(request, "verification/inscriptions.html", {"elements": elements})


@login_required
@require_POST
def decision_inscription(request, pk):
    _controler_acces(request)
    compte = get_object_or_404(Utilisateur, pk=pk, role=Utilisateur.Role.ETUDIANT)
    action = request.POST.get("action")
    if action == "valider":
        compte.statut_compte = Utilisateur.StatutCompte.VALIDE
        messages.success(request, f"Compte de {compte.get_full_name()} validé.")
    elif action == "refuser":
        compte.statut_compte = Utilisateur.StatutCompte.REFUSE
        messages.warning(request, f"Compte de {compte.get_full_name()} refusé.")
    else:
        raise BadRequest("Action inconnue.")
    compte.methode_validation = Utilisateur.MethodeValidation.MANUELLE
    compte.save(update_fields=["statut_compte", "methode_validation"])
    return redirect("inscriptions_en_attente")


@login_required
def preuve_inscription(request, pk):
    """Sert la preuve déposée : réservé aux agents, le dossier n'est jamais public."""
    _controler_acces(request)
    compte = get_object_or_404(Utilisateur, pk=pk, role=Utilisateur.Role.ETUDIANT)
    if not compte.preuve_inscription:
        raise Http404
    return FileResponse(compte.preuve_inscription.open("rb"))