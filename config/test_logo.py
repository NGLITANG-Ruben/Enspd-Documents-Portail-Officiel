from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from comptes.models import Utilisateur

URL_LOGO = "/static/img/logo-enspd.png"


class LogoTests(TestCase):
    def test_le_fichier_du_logo_existe_et_est_une_image_png(self):
        chemin = settings.BASE_DIR / "static" / "img" / "logo-enspd.png"
        self.assertTrue(chemin.is_file(), "static/img/logo-enspd.png est introuvable.")
        self.assertEqual(chemin.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertLess(chemin.stat().st_size, 500 * 1024)

    def test_le_logo_est_present_sur_les_pages_publiques(self):
        for nom in ("accueil", "connexion", "inscription"):
            with self.subTest(page=nom):
                self.assertContains(self.client.get(reverse(nom)), URL_LOGO)

    def test_le_logo_est_present_sur_les_pages_connectees(self):
        etudiant = Utilisateur.objects.create_user(
            username="22G00500", email="e@test.local", password="Portail-ENSPD-2026!",
            statut_compte=Utilisateur.StatutCompte.VALIDE,
        )
        self.client.force_login(etudiant)
        for nom in ("espace", "mes_demandes", "catalogue", "annonces"):
            with self.subTest(page=nom):
                self.assertContains(self.client.get(reverse(nom)), URL_LOGO)

    def test_le_logo_est_present_dans_l_administration(self):
        self.assertContains(self.client.get(reverse("admin:login")), URL_LOGO)
        racine = Utilisateur.objects.create_superuser(
            username="ROOT", email="root@test.local", password="Portail-ENSPD-2026!"
        )
        self.client.force_login(racine)
        self.assertContains(self.client.get(reverse("admin:index")), URL_LOGO)

    def test_le_logo_disparait_a_l_impression(self):
        self.assertContains(self.client.get(reverse("accueil")), "@media print")
