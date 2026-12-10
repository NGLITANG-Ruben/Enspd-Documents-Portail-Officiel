import re
from datetime import date

# Matricule ENSPD : 8 caractères, par exemple 22G00500.
#   22    année d'entrée sur 2 chiffres (22 = 2022)
#   G     lettre fixe, symbole de l'établissement
#   00500 numéro unique de l'étudiant pour l'année, de 00001 à 99999
FORMAT_MATRICULE = re.compile(r"^(\d{2})G(\d{5})$")
EXEMPLE_MATRICULE = "22G00500"


def normaliser_matricule(valeur):
    """Majuscules, sans espaces ni séparateurs : '22g-00500' devient '22G00500'."""
    return re.sub(r"[\s\-_./]", "", valeur or "").upper()


def matricule_valide(valeur):
    """Vrai si la valeur, une fois normalisée, respecte le format ENSPD."""
    correspondance = FORMAT_MATRICULE.match(normaliser_matricule(valeur))
    return bool(correspondance) and correspondance.group(2) != "00000"


def annee_entree(valeur, aujourdhui=None):
    """Année d'entrée déduite du matricule (22G00500 donne 2022), ou None si invalide.
    Un nombre à 2 chiffres supérieur à l'année en cours désigne le siècle précédent."""
    if not matricule_valide(valeur):
        return None
    deux_chiffres = int(normaliser_matricule(valeur)[:2])
    annee_courante = (aujourdhui or date.today()).year
    annee = 2000 + deux_chiffres
    return annee if annee <= annee_courante else annee - 100
