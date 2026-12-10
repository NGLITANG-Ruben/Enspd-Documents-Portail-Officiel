import os
import secrets
import subprocess
import sys

from django.conf import settings
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from comptes.models import Utilisateur

MOT_DE_PASSE = "Portail-ENSPD-2026!"


class EnTetesEtCookiesTests(TestCase):
    def test_en_tetes_de_securite_sur_chaque_reponse(self):
        reponse = self.client.get(reverse("accueil"))
        self.assertEqual(reponse["X-Frame-Options"], "DENY")
        self.assertEqual(reponse["X-Content-Type-Options"], "nosniff")
        self.assertEqual(reponse["Referrer-Policy"], "same-origin")
        self.assertEqual(reponse["Cross-Origin-Opener-Policy"], "same-origin")

    def test_reglages_des_cookies(self):
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertEqual(settings.CSRF_COOKIE_SAMESITE, "Lax")

    def test_le_cookie_de_session_est_inaccessible_au_javascript(self):
        Utilisateur.objects.create_user(
            username="19C078", email="a@test.local", password=MOT_DE_PASSE
        )
        reponse = self.client.post(
            reverse("connexion"), {"identifiant": "19C078", "mot_de_passe": MOT_DE_PASSE}
        )
        cookie = reponse.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")


class CsrfTests(TestCase):
    def test_un_formulaire_sans_jeton_est_refuse(self):
        client = Client(enforce_csrf_checks=True)
        for nom in ("connexion", "inscription", "deconnexion"):
            with self.subTest(vue=nom):
                self.assertEqual(client.post(reverse(nom), {}).status_code, 403)


class FichiersPrivesTests(TestCase):
    def test_aucune_adresse_ne_sert_les_fichiers_deposes(self):
        for adresse in (
            "/pieces/abc.pdf",
            "/preuves/abc.pdf",
            "/fichiers_prives/pieces/abc.pdf",
            "/media/pieces/abc.pdf",
        ):
            with self.subTest(adresse=adresse):
                self.assertEqual(self.client.get(adresse).status_code, 404)

    def test_le_dossier_prive_n_est_pas_un_dossier_statique(self):
        self.assertEqual(settings.MEDIA_ROOT.name, "fichiers_prives")
        self.assertNotIn(str(settings.MEDIA_ROOT), [str(d) for d in settings.STATICFILES_DIRS])


class DepotGitTests(SimpleTestCase):
    def test_les_donnees_sensibles_sont_ignorees_par_git(self):
        lignes = {
            ligne.strip()
            for ligne in (settings.BASE_DIR / ".gitignore").read_text(encoding="utf-8").splitlines()
        }
        for motif in ("db.sqlite3", "venv/", ".env", "fichiers_prives/", "donnees_reelles/"):
            with self.subTest(motif=motif):
                self.assertIn(motif, lignes)


class ReglagesDeProductionTests(SimpleTestCase):
    """Lance de vrais processus Python avec les variables d'environnement de production."""

    def lancer(self, *arguments, **env):
        environnement = {k: v for k, v in os.environ.items() if not k.startswith("DJANGO_")}
        environnement.update(env)
        return subprocess.run(
            [sys.executable, "manage.py", "check", *arguments],
            cwd=settings.BASE_DIR,
            env=environnement,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def production(self, **extra):
        return {
            "DJANGO_DEBUG": "0",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "DJANGO_ALLOWED_HOSTS": "portail.exemple.org",
            "DJANGO_EMAIL_HOST": "smtp.exemple.org",
            "DJANGO_EMAIL_HOST": "smtp.exemple.org",
            **extra,
        }

    def test_la_production_complete_ne_declenche_aucun_avertissement(self):
        resultat = self.lancer("--deploy", "--fail-level", "WARNING", **self.production())
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)

    def test_la_production_exige_une_cle_secrete(self):
        env = self.production()
        del env["DJANGO_SECRET_KEY"]
        resultat = self.lancer(**env)
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", resultat.stderr)

    def test_la_production_exige_des_hotes_autorises(self):
        env = self.production()
        del env["DJANGO_ALLOWED_HOSTS"]
        resultat = self.lancer(**env)
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("DJANGO_ALLOWED_HOSTS", resultat.stderr)

    def test_le_developpement_fonctionne_sans_aucune_variable(self):
        resultat = self.lancer()
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)

    def test_la_production_exige_un_serveur_de_messagerie(self):
        env = self.production()
        del env["DJANGO_EMAIL_HOST"]
        resultat = self.lancer(**env)
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("DJANGO_EMAIL_HOST", resultat.stderr)

    def test_la_production_exige_un_serveur_de_messagerie(self):
        env = self.production()
        del env["DJANGO_EMAIL_HOST"]
        resultat = self.lancer(**env)
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("DJANGO_EMAIL_HOST", resultat.stderr)