from django.contrib import messages
from django.core.exceptions import BadRequest
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comptes.decorateurs import role_requis
from comptes.models import Utilisateur

from . import moteur

agent_scolarite_requis = role_requis(Utilisateur.Role.AGENT_SCOLARITE)


@agent_scolarite_requis
def inscriptions_en_attente(request):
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


@require_POST
@agent_scolarite_requis
def decision_inscription(request, pk):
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


@agent_scolarite_requis
def preuve_inscription(request, pk):
    """Sert la preuve déposée : réservé aux agents, le dossier n'est jamais public."""
    compte = get_object_or_404(Utilisateur, pk=pk, role=Utilisateur.Role.ETUDIANT)
    if not compte.preuve_inscription:
        raise Http404
    return FileResponse(compte.preuve_inscription.open("rb"))