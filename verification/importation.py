import csv
import io

from django.db import transaction

from comptes.outils import normaliser_matricule

from .models import ReferenceEtudiant


def _lire(fichier):
    brut = fichier.read()
    try:
        texte = brut.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = brut.decode("cp1252", errors="replace")  # Excel français
    entete = texte.splitlines()[0] if texte.strip() else ""
    delimiteur = ";" if entete.count(";") >= entete.count(",") else ","
    return csv.DictReader(io.StringIO(texte), delimiter=delimiteur)


@transaction.atomic
def importer(fichier, source):
    """Importe un CSV (colonnes : nom, matricule, promotion, filiere). Retourne un bilan."""
    lecteur = _lire(fichier)
    colonnes = [(c or "").strip().lower() for c in (lecteur.fieldnames or [])]
    if "nom" not in colonnes or "matricule" not in colonnes:
        raise ValueError(
            "Le fichier doit contenir au moins les colonnes « nom » et « matricule »."
        )
    lecteur.fieldnames = colonnes
    bilan = {"crees": 0, "mis_a_jour": 0, "ignores": 0}
    for ligne in lecteur:
        nom = (ligne.get("nom") or "").strip()
        matricule = normaliser_matricule(ligne.get("matricule"))
        if not nom or not matricule or len(matricule) > 20:
            bilan["ignores"] += 1
            continue
        _, cree = ReferenceEtudiant.objects.update_or_create(
            matricule=matricule,
            defaults={
                "nom_affiche": nom[:255],
                "promotion": (ligne.get("promotion") or "").strip()[:50],
                "filiere": (ligne.get("filiere") or "").strip()[:100],
                "source": source,
            },
        )
        bilan["crees" if cree else "mis_a_jour"] += 1
    return bilan