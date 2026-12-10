from datetime import date

from django.test import SimpleTestCase

from .outils import annee_entree, matricule_valide, normaliser_matricule


class FormatMatriculeTests(SimpleTestCase):
    def test_matricules_valides(self):
        for matricule in ("22G00500", "25G00001", "22G04060", "99G99999", "00G00001"):
            with self.subTest(matricule=matricule):
                self.assertTrue(matricule_valide(matricule))

    def test_ecritures_toleree(self):
        for matricule in ("22g00500", " 22G 00500 ", "22g-00500", "22G.00500", "22G/00500"):
            with self.subTest(matricule=matricule):
                self.assertTrue(matricule_valide(matricule))
                self.assertEqual(normaliser_matricule(matricule), "22G00500")

    def test_matricules_invalides(self):
        for matricule in (
            "", None, "22G0050", "22G005000", "22A00500", "2XG00500",
            "G2200500", "22G0050A", "22G00000", "22-G00500X", "222G00500", "19C078",
        ):
            with self.subTest(matricule=matricule):
                self.assertFalse(matricule_valide(matricule))

    def test_annee_d_entree(self):
        aujourdhui = date(2026, 12, 9)
        self.assertEqual(annee_entree("22G00500", aujourdhui), 2022)
        self.assertEqual(annee_entree("25g-00001", aujourdhui), 2025)
        self.assertEqual(annee_entree("26G00001", aujourdhui), 2026)
        self.assertEqual(annee_entree("85G00001", aujourdhui), 1985)

    def test_annee_d_entree_d_un_matricule_invalide(self):
        self.assertIsNone(annee_entree("19C078"))
        self.assertIsNone(annee_entree(None))
