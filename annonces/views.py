from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from comptes.decorateurs import compte_valide_requis, role_requis
from comptes.models import Utilisateur

from .droits import categories_autorisees, peut_gerer
from .forms import AnnonceForm
from .models import Annonce, Categorie, Like

TAILLE_PAGE = 10

editeur_requis = role_requis(
    Utilisateur.Role.AGENT_SCOLARITE,
    Utilisateur.Role.AGENT_STAGES,
    Utilisateur.Role.AGENT_AFFAIRES,
)


def _retour(request, annonce):
    """Revient à la page d'où vient l'action, si l'adresse est sûre."""
    cible = request.POST.get("retour", "")
    if not url_has_allowed_host_and_scheme(
        cible, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        cible = reverse("annonce_detail", args=[annonce.pk])
    return redirect(cible)


def _annonce_gerable(request, pk):
    annonce = get_object_or_404(Annonce, pk=pk)
    if not peut_gerer(request.user, annonce):
        raise PermissionDenied
    return annonce


@compte_valide_requis
def liste(request):
    archives = request.GET.get("archives") == "1"
    categorie = request.GET.get("categorie", "")
    annonces = Annonce.objects.pour(request.user)
    annonces = annonces.archivees() if archives else annonces.actives()
    if categorie in Categorie.values:
        annonces = annonces.filter(categorie=categorie)
    page = Paginator(annonces, TAILLE_PAGE).get_page(request.GET.get("page"))
    lignes = list(page.object_list)
    for annonce in lignes:
        annonce.gerable = peut_gerer(request.user, annonce)
    return render(
        request,
        "annonces/liste.html",
        {
            "annonces": lignes,
            "page": page,
            "categories": Categorie.choices,
            "categorie": categorie,
            "archives": archives,
            "peut_publier": bool(categories_autorisees(request.user)),
        },
    )


@compte_valide_requis
def detail(request, pk):
    annonce = get_object_or_404(Annonce.objects.pour(request.user), pk=pk)
    annonce.gerable = peut_gerer(request.user, annonce)
    return render(request, "annonces/detail.html", {"a": annonce})


@require_POST
@compte_valide_requis
def aimer(request, pk):
    """Bascule : un seul « J'aime » par utilisateur et par annonce, retirable."""
    annonce = get_object_or_404(Annonce, pk=pk)
    supprimes, _ = Like.objects.filter(annonce=annonce, utilisateur=request.user).delete()
    if not supprimes:
        Like.objects.get_or_create(annonce=annonce, utilisateur=request.user)
    return _retour(request, annonce)


@require_POST
@compte_valide_requis
def partager(request, pk):
    """Compte une copie du lien, une seule fois par session et par annonce."""
    annonce = get_object_or_404(Annonce, pk=pk)
    deja = request.session.get("annonces_partagees", [])
    if annonce.pk not in deja:
        Annonce.objects.filter(pk=annonce.pk).update(nb_partages=F("nb_partages") + 1)
        request.session["annonces_partagees"] = deja + [annonce.pk]
    nombre = Annonce.objects.values_list("nb_partages", flat=True).get(pk=annonce.pk)
    return JsonResponse({"nb_partages": nombre})


@editeur_requis
def creer(request):
    form = AnnonceForm(request.POST or None, utilisateur=request.user)
    if request.method == "POST" and form.is_valid():
        annonce = form.save(commit=False)
        annonce.auteur = request.user
        annonce.save()
        messages.success(request, "Annonce publiée.")
        return redirect("annonce_detail", pk=annonce.pk)
    return render(
        request, "annonces/formulaire.html", {"form": form, "titre_page": "Nouvelle annonce"}
    )


@editeur_requis
def modifier(request, pk):
    annonce = _annonce_gerable(request, pk)
    form = AnnonceForm(request.POST or None, instance=annonce, utilisateur=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Annonce modifiée.")
        return redirect("annonce_detail", pk=annonce.pk)
    return render(
        request,
        "annonces/formulaire.html",
        {"form": form, "titre_page": "Modifier l'annonce"},
    )


@require_POST
@editeur_requis
def archiver(request, pk):
    annonce = _annonce_gerable(request, pk)
    annonce.archivee = not annonce.archivee
    annonce.save(update_fields=["archivee", "epinglee"])
    messages.success(
        request, "Annonce archivée." if annonce.archivee else "Annonce remise en ligne."
    )
    return _retour(request, annonce)


@require_POST
@editeur_requis
def epingler(request, pk):
    annonce = _annonce_gerable(request, pk)
    if annonce.archivee:
        messages.error(request, "Une annonce archivée ne peut pas être épinglée.")
    else:
        annonce.epinglee = not annonce.epinglee
        annonce.save(update_fields=["epinglee"])
        messages.success(
            request, "Annonce épinglée." if annonce.epinglee else "Annonce désépinglée."
        )
    return _retour(request, annonce)