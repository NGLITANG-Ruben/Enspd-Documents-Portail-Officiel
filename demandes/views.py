from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from comptes.decorateurs import etudiant_valide_requis

from .droits import peut_consulter
from .forms import DemandeForm
from .models import Demande, PieceJointe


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
        {"demande": demande, "pieces": demande.pieces.all()},
    )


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