from django.test import TestCase

# Create your tests here.
from django.test import TestCase

from . import moteur
from .models import ReferenceEtudiant
from .outils import normaliser_nom


class NormalisationTests(TestCase):
    def test_casse_accents_apostrophes_et_ordre(self):
        self.assertEqual(
            normaliser_nom("  Éric  N'GUESSAN "), normaliser_nom("nguessan eric")
        )


class MoteurTests(TestCase):
    def setUp(self):
        ReferenceEtudiant.objects.create(
            nom_affiche="NGLITANG Ruben", matricule="19C078", promotion="2019", source="Test"
        )

    def test_validation_automatique(self):
        r = moteur.evaluer("ruben nglitang", "19c-078", "Promotion 2019")
        self.assertEqual(r.decision, moteur.AUTO)

    def test_matricule_inconnu(self):
        r = moteur.evaluer("Ruben Nglitang", "99Z999", "2019")
        self.assertEqual(r.decision, moteur.MANUEL)
        self.assertIsNone(r.score)

    def test_nom_proche_va_a_l_agent(self):
        r = moteur.evaluer("Ruben Nglit", "19C078", "2019")
        self.assertEqual(r.decision, moteur.MANUEL)
        self.assertTrue(75 <= r.score < 90)

    def test_nom_different_va_a_l_agent(self):
        r = moteur.evaluer("Paul Tchoua", "19C078", "2019")
        self.assertEqual(r.decision, moteur.MANUEL)
        self.assertLess(r.score, 75)

    def test_promotion_differente_va_a_l_agent(self):
        r = moteur.evaluer("Ruben Nglitang", "19C078", "2021")
        self.assertEqual(r.decision, moteur.MANUEL)