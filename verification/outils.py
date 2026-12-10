import re
import unicodedata


def _sans_accents(valeur):
    decomposee = unicodedata.normalize("NFKD", valeur or "")
    return "".join(c for c in decomposee if not unicodedata.combining(c))


def normaliser_nom(valeur):
    """Minuscules, sans accents ni ponctuation, mots triés.
    L'ordre des noms n'a donc aucune importance."""
    texte = _sans_accents(valeur).lower().replace("'", "").replace("’", "")
    return " ".join(sorted(re.findall(r"[a-z0-9]+", texte)))


def normaliser_texte(valeur):
    """Version compacte pour comparer des libellés comme la promotion."""
    return "".join(re.findall(r"[a-z0-9]+", _sans_accents(valeur).lower()))