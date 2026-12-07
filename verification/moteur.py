from dataclasses import dataclass
from difflib import SequenceMatcher

from comptes.outils import normaliser_matricule

from .models import ReferenceEtudiant
from .outils import normaliser_nom, normaliser_texte

AUTO = "auto"
MANUEL = "manuel"
SEUIL_AUTO = 90   # en dessous : vérification par un agent
SEUIL_DOUTE = 75  # sert seulement à formuler le message


@dataclass
class Resultat:
    decision: str
    score: float | None
    raison: str
    reference: ReferenceEtudiant | None = None


def similarite(a, b):
    """Ressemblance de 0 à 100 entre deux noms, indépendante de la casse,
    des accents et de l'ordre des mots."""
    ratio = SequenceMatcher(None, normaliser_nom(a), normaliser_nom(b)).ratio()
    return round(ratio * 100, 1)


def promotions_compatibles(saisie, reference):
    """Vrai si les deux promotions sont identiques ou si l'une contient l'autre
    (par exemple « Promotion 2019 » et « 2019 »)."""
    a, b = normaliser_texte(saisie), normaliser_texte(reference)
    if not a or not b:
        return False
    if a == b:
        return True
    return min(len(a), len(b)) >= 2 and (a in b or b in a)


def evaluer(nom_complet, matricule, promotion):
    reference = ReferenceEtudiant.objects.filter(
        matricule=normaliser_matricule(matricule)
    ).first()
    if reference is None:
        return Resultat(MANUEL, None, "Matricule introuvable dans les listes de référence.")

    score = similarite(nom_complet, reference.nom_affiche)
    promo_ok = promotions_compatibles(promotion, reference.promotion)

    if score >= SEUIL_AUTO and promo_ok:
        return Resultat(
            AUTO, score, f"Matricule, nom ({score:.0f} %) et promotion concordent.", reference
        )

    raisons = []
    if score < SEUIL_DOUTE:
        raisons.append(f"Nom très différent de la liste ({score:.0f} %).")
    elif score < SEUIL_AUTO:
        raisons.append(f"Nom proche mais pas identique ({score:.0f} %).")
    if not promo_ok:
        if reference.promotion:
            raisons.append(
                f"Promotion saisie « {promotion} » différente de la liste « {reference.promotion} »."
            )
        else:
            raisons.append("La liste ne précise pas la promotion.")
    return Resultat(MANUEL, score, " ".join(raisons), reference)