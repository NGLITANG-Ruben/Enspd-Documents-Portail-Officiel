from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import BadRequest
from django.db import IntegrityError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from annonces.models import Annonce
from comptes.decorateurs import etudiant_valide_requis
from comptes.decorateurs import etudiant_valide_requis, role_requis
from comptes.models import Utilisateur
from comptes import limitation
from .droits import demandes_visibles, peut_consulter
from .models import DELAI_RELANCE_JOURS, STATUTS_ATTENTE_AGENT, Demande, PieceJointe, Statut

from .droits import demandes_visibles, peut_consulter, peut_traiter
from .forms import CodeRetraitForm, DemandeForm, RedepotForm
from .services import (
    ACTIONS_AGENT, TransitionInterdite, actions_disponibles, changer_statut, redeposer,
)

from .droits import peut_consulter
from .forms import DemandeForm, RedepotForm
from .models import Demande, PieceJointe, Statut
from .services import TransitionInterdite, changer_statut, redeposer
from .statistiques import calculer as calculer_statistiques

@etudiant_valide_requis
def mes_demandes(request):
    demandes = Demande.objects.filter(etudiant=request.user).select_related("type_document")
    return render(
        request,
        "demandes/liste.html",
        {"demandes": demandes, "bandeau": Annonce.objects.actives().first()},
    )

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
    peut_agir = peut_traiter(request.user, demande)
    actions = actions_disponibles(demande) if peut_agir else []
    return render(
        request,
        "demandes/detail.html",
        {
            "demande": demande,
            "pieces": demande.pieces.all(),
            "historique": demande.historique.all(),
            "est_proprietaire": demande.etudiant_id == request.user.pk,
            "peut_agir": peut_agir,
            "actions": actions,
            "propose_lieu": any(a["nom"] == "mettre_a_disposition" for a in actions),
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
    

agent_requis = role_requis(
    Utilisateur.Role.AGENT_SCOLARITE, Utilisateur.Role.AGENT_STAGES
)

TAILLE_PAGE = 20


@agent_requis
def liste_agent(request):
    visibles = (
        demandes_visibles(request.user)
        .avec_activite()
        .select_related("type_document", "etudiant")
        .order_by("-date_creation", "-pk")
    )
    limite = timezone.now() - timedelta(days=DELAI_RELANCE_JOURS)

    compteurs = {
        "soumises": visibles.filter(statut=Statut.SOUMISE).count(),
        "en_verification": visibles.filter(statut=Statut.EN_VERIFICATION).count(),
        "a_signer": visibles.filter(statut=Statut.EN_ATTENTE_SIGNATURE).count(),
        "en_retard": visibles.filter(
            statut__in=STATUTS_ATTENTE_AGENT, derniere_activite__lte=limite
        ).count(),
    }

    statut = request.GET.get("statut", "")
    recherche = request.GET.get("q", "").strip()
    demandes = visibles
    if statut == "en_retard":
        demandes = demandes.filter(
            statut__in=STATUTS_ATTENTE_AGENT, derniere_activite__lte=limite
        ).order_by("derniere_activite", "pk")
    elif statut in Statut.values:
        demandes = demandes.filter(statut=statut)
    if recherche:
        demandes = demandes.filter(
            Q(numero_suivi__icontains=recherche)
            | Q(etudiant__matricule__icontains=recherche)
            | Q(etudiant__username__icontains=recherche)
            | Q(etudiant__last_name__icontains=recherche)
            | Q(etudiant__first_name__icontains=recherche)
        )

    page = Paginator(demandes, TAILLE_PAGE).get_page(request.GET.get("page"))
    lignes = list(page.object_list)
    for d in lignes:
        d.en_retard = (
            d.statut in STATUTS_ATTENTE_AGENT and d.derniere_activite <= limite
        )
    return render(
        request,
        "demandes/liste_agent.html",
        {
            "lignes": lignes,
            "page": page,
            "compteurs": compteurs,
            "statuts": Statut.choices,
            "statut": statut,
            "q": recherche,
        },
    )


@require_POST
@agent_requis
def action(request, pk):
    demande = get_object_or_404(demandes_visibles(request.user), pk=pk)
    nom = request.POST.get("action", "")
    if nom not in ACTIONS_AGENT:
        raise BadRequest("Action inconnue.")
    sources, cible, _, exige_commentaire = ACTIONS_AGENT[nom]
    commentaire = request.POST.get("commentaire", "").strip()[:1000]
    lieu = request.POST.get("lieu", "").strip()[:200]

    if demande.statut not in sources:
        messages.error(
            request,
            "Cette action n'est plus possible : la demande est "
            f"« {Statut(demande.statut).label} ».",
        )
    elif exige_commentaire and not commentaire:
        messages.error(request, "Un commentaire est obligatoire pour cette action.")
    else:
        try:
            changer_statut(demande, cible, request.user, commentaire, lieu)
        except TransitionInterdite as erreur:
            messages.error(request, str(erreur))
        else:
            messages.success(request, f"Statut mis à jour : {Statut(cible).label}.")
    return redirect("demande_detail", pk=demande.pk)

LIMITE_RETRAIT = {
    "maximum": 10,
    "fenetre": timedelta(minutes=10),
    "blocage": timedelta(minutes=10),
}


@agent_requis
def retrait(request):
    """Remise au guichet : l'agent saisit le code, contrôle l'identité, puis confirme."""
    form = CodeRetraitForm(request.POST or None)
    demande = None
    if request.method == "POST" and form.is_valid():
        cle = f"retrait:{request.user.pk}"
        if limitation.est_bloque(cle):
            messages.error(
                request,
                f"Trop de codes incorrects. Réessayez dans {limitation.minutes_restantes(cle)} minute(s).",
            )
            return render(request, "demandes/retrait.html", {"form": form, "demande": None})
        demande = (
            demandes_visibles(request.user)
            .select_related("type_document", "etudiant")
            .filter(statut=Statut.PRETE_A_RETIRER, code_retrait=form.cleaned_data["code"])
            .first()
        )
        if demande is None:
            limitation.enregistrer_echec(cle, **LIMITE_RETRAIT)
            messages.error(
                request, "Code inconnu, déjà utilisé ou demande d'un autre service."
            )
        else:
            limitation.reinitialiser(cle)
            if "confirmer" in request.POST:
                try:
                    changer_statut(
                        demande, Statut.RETIREE, request.user, "Retrait confirmé au guichet."
                    )
                except TransitionInterdite as erreur:
                    messages.error(request, str(erreur))
                else:
                    messages.success(
                        request, f"Remise enregistrée pour {demande.numero_suivi}."
                    )
                    return redirect("agent_liste")
    return render(request, "demandes/retrait.html", {"form": form, "demande": demande})

super_admin_requis = role_requis()  # le super admin passe toujours : aucun autre rôle n'est listé


@super_admin_requis
def statistiques(request):
    return render(request, "demandes/statistiques.html", {"s": calculer_statistiques()})