from django.core.exceptions import ValidationError

TAILLE_MAX = 5 * 1024 * 1024  # 5 Mo

# Les premiers octets d'un vrai fichier de chaque format.
SIGNATURES = {
    ".pdf": (b"%PDF-",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
}


def valider_piece(fichier):
    """Vérifie l'extension, la taille ET le contenu réel du fichier."""
    nom = fichier.name.lower()
    extension = "." + nom.rsplit(".", 1)[-1] if "." in nom else ""
    if extension not in SIGNATURES:
        raise ValidationError("Formats acceptés : PDF, JPG ou PNG.")
    if fichier.size > TAILLE_MAX:
        raise ValidationError("Le fichier dépasse 5 Mo.")
    debut = fichier.read(8)
    fichier.seek(0)
    if not any(debut.startswith(signature) for signature in SIGNATURES[extension]):
        raise ValidationError("Le contenu du fichier ne correspond pas à son format.")
    return fichier