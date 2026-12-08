import io

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

POLICE = "Helvetica"
POLICE_GRAS = "Helvetica-Bold"
MARGE = 20 * mm


def _sur(texte):
    """Remplace les caractères que la police standard ne sait pas dessiner."""
    return (texte or "").encode("cp1252", errors="replace").decode("cp1252")


def generer_recepisse(demande, pieces, date_depot, maintenant):
    """Retourne le récépissé de la demande sous forme d'octets PDF.
    Les dates reçues sont déjà converties à l'heure locale."""
    tampon = io.BytesIO()
    c = canvas.Canvas(tampon, pagesize=A4, pageCompression=0, invariant=1)
    largeur, hauteur = A4
    c.setTitle(_sur(f"Récépissé {demande.numero_suivi}"))
    c.setAuthor("ENSPD - Documents officiels")

    y = hauteur - MARGE
    c.setFont(POLICE_GRAS, 11)
    c.drawString(MARGE, y, "ENSPD - École Nationale Supérieure Polytechnique de Douala")
    y -= 8 * mm
    c.setFont(POLICE_GRAS, 20)
    c.drawString(MARGE, y, _sur("Récépissé de demande"))
    y -= 5 * mm
    c.setLineWidth(0.8)
    c.line(MARGE, y, largeur - MARGE, y)

    # QR code : uniquement le numéro de suivi, jamais le code de retrait.
    taille_qr = 38 * mm
    widget = QrCodeWidget(demande.numero_suivi)
    x1, y1, x2, y2 = widget.getBounds()
    dessin = Drawing(
        taille_qr,
        taille_qr,
        transform=[taille_qr / (x2 - x1), 0, 0, taille_qr / (y2 - y1), 0, 0],
    )
    dessin.add(widget)
    renderPDF.draw(dessin, c, largeur - MARGE - taille_qr, y - 8 * mm - taille_qr)

    y -= 14 * mm
    c.setFont(POLICE, 10)
    c.drawString(MARGE, y, _sur("Numéro de suivi"))
    y -= 8 * mm
    c.setFont(POLICE_GRAS, 18)
    c.drawString(MARGE, y, _sur(demande.numero_suivi))

    etudiant = demande.etudiant
    lignes = [
        ("Document", demande.type_document.nom),
        ("Période", f"{demande.get_periode_display()}, {demande.annee_academique}"),
        ("Demandeur", etudiant.get_full_name() or etudiant.username),
        ("Matricule", etudiant.matricule or "-"),
        ("Service", demande.type_document.get_service_display()),
        ("Demande déposée le", f"{date_depot:%d/%m/%Y à %H:%M}"),
    ]
    y -= 16 * mm
    for libelle, valeur in lignes:
        c.setFont(POLICE_GRAS, 10)
        c.drawString(MARGE, y, _sur(libelle))
        c.setFont(POLICE, 10)
        c.drawString(MARGE + 45 * mm, y, _sur(valeur))
        y -= 6.5 * mm

    c.setFont(POLICE_GRAS, 10)
    c.drawString(MARGE, y, "Motif")
    c.setFont(POLICE, 10)
    morceaux = simpleSplit(_sur(demande.motif or "Non précisé"), POLICE, 10, 125 * mm)
    for ligne in morceaux[:4]:
        c.drawString(MARGE + 45 * mm, y, ligne)
        y -= 5 * mm
    y -= 3 * mm

    c.setFont(POLICE_GRAS, 10)
    c.drawString(MARGE, y, _sur("Pièces déposées"))
    y -= 6 * mm
    c.setFont(POLICE, 10)
    for piece in pieces:
        texte = f"- {piece.get_categorie_display()} ({piece.nom_original or 'fichier'})"
        for ligne in simpleSplit(_sur(texte), POLICE, 10, largeur - 2 * MARGE - 5 * mm)[:2]:
            c.drawString(MARGE + 3 * mm, y, ligne)
            y -= 5 * mm
    if not pieces:
        c.drawString(MARGE + 3 * mm, y, "Aucune")
        y -= 5 * mm

    y -= 8 * mm
    c.line(MARGE, y, largeur - MARGE, y)
    y -= 7 * mm
    c.setFont(POLICE_GRAS, 10)
    c.drawString(MARGE, y, "Important")
    y -= 5.5 * mm
    c.setFont(POLICE, 9.5)
    consignes = [
        "Ce récépissé prouve le dépôt de votre demande. Il ne remplace pas le document officiel.",
        "Vous serez prévenu(e) par e-mail à chaque étape, puis quand votre document sera prêt.",
        "Le retrait se fait au guichet indiqué, avec le code de retrait reçu par e-mail",
        "et une pièce d'identité. Aucun frais n'est demandé.",
        "Ne communiquez jamais votre code de retrait à un tiers.",
    ]
    for ligne in consignes:
        c.drawString(MARGE, y, _sur(ligne))
        y -= 5 * mm

    c.setFont(POLICE, 8)
    c.drawString(MARGE, MARGE - 5 * mm, _sur(f"Édité le {maintenant:%d/%m/%Y à %H:%M}"))
    c.showPage()
    c.save()
    return tampon.getvalue()