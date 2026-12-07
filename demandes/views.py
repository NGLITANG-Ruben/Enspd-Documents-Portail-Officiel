from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comptes.decorateurs import etudiant_valide_requis

from .droits import peut_consulter
from .forms import DemandeForm, RedepotForm
from .models import Demande, PieceJointe, Statut
from .services import TransitionInterdite, changer_statut, redeposer


@etudiant_valide_requis
def mes_demandes(request):
    demandes = Demande.objects.filter(etudiant=request.user).select_related("type_document")
    return render(request, "demandes/liste.html", {"demandes": demandes})


@etudiant_valide_requis
def nouvelle(request):
    form = DemandeForm(request.POST or None, request.FILES or None, etudiant=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            demande = form.enregistrer()
        except IntegrityError:
            form.add_error(
                None,
                "Vous avez déjà une demande en cours pour ce document et cette période.",
            )
        else:
            messages.success(request, f"Demande {demande.numero_suivi} envoyée.")
            return redirect("demande_detail", pk=demande.pk)
    return render(request, "demandes/nouvelle.html", {"form": form})


@login_required
def detail(request, pk):
    demande = get_object_or_404(
        Demande.objects.select_related("type_document", "etudiant"), pk=pk
    )
    if not peut_consulter(request.user, demande):
        raise Http404
    return render(
        request,
        "demandes/detail.html",
        {
            "demande": demande,
            "pieces": demande.pieces.all(),
            "historique": demande.historique.all(),
            "est_proprietaire": demande.etudiant_id == request.user.pk,
        },
    )


@require_POST
@etudiant_valide_requis
def annuler(request, pk):
    demande = get_object_or_404(Demande, pk=pk, etudiant=request.user)
    try:
        changer_statut(demande, Statut.ANNULEE, request.user, "Annulation par l'étudiant.")
    except TransitionInterdite:
        messages.error(
            request,
            "Cette demande ne peut plus être annulée : elle a déjà été prise en charge. "
            "Contactez le service concerné.",
        )
    else:
        messages.success(request, f"Demande {demande.numero_suivi} annulée.")
    return redirect("demande_detail", pk=demande.pk)


@etudiant_valide_requis
def redepot(request, pk):
    demande = get_object_or_404(Demande, pk=pk, etudiant=request.user)
    if demande.statut != Statut.PIECES_A_CORRIGER:
        messages.error(request, "Cette demande n'attend aucune correction.")
        return redirect("demande_detail", pk=demande.pk)
    form = RedepotForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        redeposer(
            demande,
            request.user,
            form.cleaned_data.get("quitus"),
            form.cleaned_data.get("lettre"),
        )
        messages.success(request, "Pièces envoyées. Votre demande repasse en vérification.")
        return redirect("demande_detail", pk=demande.pk)
    return render(request, "demandes/redepot.html", {"form": form, "demande": demande})


@login_required
def piece(request, pk):
    """Sert une pièce jointe : le dossier n'est jamais public, chaque accès est contrôlé."""
    piece = get_object_or_404(
        PieceJointe.objects.select_related("demande__type_document"), pk=pk
    )
    if not peut_consulter(request.user, piece.demande):
        raise Http404
    try:
        return FileResponse(piece.fichier.open("rb"), filename=piece.nom_original or None)
    except FileNotFoundError:
        raise Http404