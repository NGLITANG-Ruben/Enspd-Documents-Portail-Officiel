import re


def normaliser_matricule(valeur):
    """Majuscules, sans espaces ni séparateurs : '19c-078' devient '19C078'."""
    return re.sub(r"[\s\-_./]", "", valeur or "").upper()