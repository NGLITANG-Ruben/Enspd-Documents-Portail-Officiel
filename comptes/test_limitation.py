from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from . import limitation
from .models import LimiteTentatives

FENETRE = timedelta(minutes=15)
BLOCAGE = timedelta(minutes=15)


class LimitationTests(TestCase):
    def setUp(self):
        self.t0 = timezone.now()

    def echecs(self, cle, nombre, maintenant=None, maximum=3):
        for _ in range(nombre):
            limitation.enregistrer_echec(cle, maximum, FENETRE, BLOCAGE, maintenant or self.t0)

    def test_sous_le_seuil_pas_de_blocage(self):
        self.echecs("a", 2)
        self.assertFalse(limitation.est_bloque("a", self.t0))

    def test_au_seuil_le_blocage_commence(self):
        self.echecs("a", 3)
        self.assertTrue(limitation.est_bloque("a", self.t0))
        self.assertEqual(limitation.minutes_restantes("a", self.t0), 15)

    def test_le_blocage_prend_fin(self):
        self.echecs("a", 3)
        apres = self.t0 + timedelta(minutes=16)
        self.assertFalse(limitation.est_bloque("a", apres))
        self.assertEqual(limitation.minutes_restantes("a", apres), 0)

    def test_pendant_le_blocage_les_essais_ne_prolongent_rien(self):
        self.echecs("a", 3)
        avant = LimiteTentatives.objects.get()
        self.echecs("a", 5, self.t0 + timedelta(minutes=5))
        apres = LimiteTentatives.objects.get()
        self.assertEqual((apres.echecs, apres.bloque_jusqu_a), (avant.echecs, avant.bloque_jusqu_a))

    def test_apres_le_blocage_le_compteur_repart_de_zero(self):
        self.echecs("a", 3)
        plus_tard = self.t0 + timedelta(minutes=20)
        self.echecs("a", 1, plus_tard)
        ligne = LimiteTentatives.objects.get()
        self.assertEqual(ligne.echecs, 1)
        self.assertFalse(limitation.est_bloque("a", plus_tard))

    def test_une_fenetre_expiree_remet_le_compteur_a_zero(self):
        self.echecs("a", 2)
        self.echecs("a", 1, self.t0 + timedelta(minutes=20))
        self.assertEqual(LimiteTentatives.objects.get().echecs, 1)
        self.assertFalse(limitation.est_bloque("a", self.t0 + timedelta(minutes=20)))

    def test_les_cles_sont_independantes(self):
        self.echecs("a", 3)
        self.assertTrue(limitation.est_bloque("a", self.t0))
        self.assertFalse(limitation.est_bloque("b", self.t0))

    def test_reinitialiser(self):
        self.echecs("a", 3)
        limitation.reinitialiser("a")
        self.assertFalse(limitation.est_bloque("a", self.t0))
        self.assertEqual(LimiteTentatives.objects.count(), 0)

    def test_une_cle_tres_longue_est_acceptee_et_jamais_stockee_en_clair(self):
        cle = "connexion:" + "x" * 5000
        self.echecs(cle, 3)
        self.assertTrue(limitation.est_bloque(cle, self.t0))
        stockee = LimiteTentatives.objects.get().cle
        self.assertEqual(len(stockee), 64)
        self.assertNotIn("connexion", stockee)