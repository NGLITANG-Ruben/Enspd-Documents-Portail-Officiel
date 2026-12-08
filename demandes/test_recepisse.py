import datetime
from types import SimpleNamespace

from unittest import mock

from reportlab.graphics.barcode.qr import QrCodeWidget

from django.test import SimpleTestCase

from .recepisse import generer_recepisse

DATE = datetime.datetime(2026, 12, 7, 9, 30)
MAINTENANT = datetime.datetime(2026, 12, 7, 10, 0)


def fausse_demande(motif="Dossier de candidature"):
    type_document = SimpleNamespace(
        nom="Diplôme de Licence (L3, sciences de l'ingénieur)",
        get_service_display=lambda: "Scolarité",
    )
    etudiant = SimpleNamespace(
        get_full_name=lambda: "Ruben Nglitang", username="19C078", matricule="19C078"
    )
    return SimpleNamespace(
        numero_suivi="ENS-2026-00042",
        etudiant=etudiant,
        type_document=type_document,
        get_periode_display=lambda: "Semestre 1",
        annee_academique="2025-2026",
        motif=motif,
    )


def fausse_piece(nom):
    return SimpleNamespace(
        get_categorie_display=lambda: "Quitus et reçus de paiement", nom_original=nom
    )


class GenerateurTests(SimpleTestCase):
    def test_pdf_valide_avec_les_informations_essentielles(self):
        contenu = generer_recepisse(
            fausse_demande(), [fausse_piece("quitus.pdf")], DATE, MAINTENANT
        )
        self.assertTrue(contenu.startswith(b"%PDF"))
        self.assertIn(b"ENS-2026-00042", contenu)
        self.assertIn(b"19C078", contenu)
        self.assertIn(b"Ruben Nglitang", contenu)
        self.assertIn(b"quitus.pdf", contenu)

    def test_caracteres_non_latins_et_motif_tres_long(self):
        contenu = generer_recepisse(
            fausse_demande(motif="Dossier de candidature " * 300),
            [fausse_piece("quitus \u4e2d\u6587.pdf")],
            DATE,
            MAINTENANT,
        )
        self.assertTrue(contenu.startswith(b"%PDF"))

    def test_sans_piece_ni_motif(self):
        contenu = generer_recepisse(fausse_demande(motif=""), [], DATE, MAINTENANT)
        self.assertTrue(contenu.startswith(b"%PDF"))
        self.assertIn(b"Aucune", contenu)

    def test_le_qr_code_ne_contient_que_le_numero_de_suivi(self):
        with mock.patch("demandes.recepisse.QrCodeWidget", wraps=QrCodeWidget) as qr:
            contenu = generer_recepisse(fausse_demande(), [], DATE, MAINTENANT)
        qr.assert_called_once_with("ENS-2026-00042")
        self.assertTrue(contenu.startswith(b"%PDF"))