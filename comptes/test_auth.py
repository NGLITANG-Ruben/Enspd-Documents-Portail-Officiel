import atexit
import re
import shutil
import tempfile
from datetime import timedelta

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from verification.models import ReferenceEtudiant

from .models import CodeOTP, Utilisateur

MEDIA_TEST = tempfile.mkdtemp(prefix="enspd_auth_")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)

MOT_DE_PASSE = "Portail-ENSPD-2026!"
PDF = b"%PDF-1.4\n% preuve de test\n"


def preuve(nom="preuve.pdf", contenu=PDF):
    return SimpleUploadedFile(nom, contenu)


def donnees(**extra):
    base = {
        "last_name": "Nglitang",
        "first_name": "Ruben",
        "email": "Ruben@Test.local",
        "matricule": "19g-00078",
        "niveau_promotion": "2019",
        "password1": MOT_DE_PASSE,
        "password2": MOT_DE_PASSE,
    }
    base.update(extra)
    return base


def dernier_code():
    """Le code à 6 chiffres lu dans le dernier e-mail envoyé."""
    return re.search(r"est : (\d{6})", mail.outbox[-1].body).group(1)


def mauvais_code(code):
    return "000000" if code != "000000" else "111111"


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class InscriptionTests(TestCase):
    def inscrire(self, **extra):
        fichiers = {"preuve_inscription": extra.pop("preuve_inscription", preuve())}
        return self.client.post(reverse("inscription"), {**donnees(**extra), **fichiers})

    def test_inscription_valide(self):
        reponse = self.inscrire()
        self.assertRedirects(reponse, reverse("saisie_code"))
        u = Utilisateur.objects.get(matricule="19G00078")
        self.assertEqual(u.username, "19G00078")
        self.assertEqual(u.email, "ruben@test.local")
        self.assertEqual(u.role, Utilisateur.Role.ETUDIANT)
        self.assertEqual(u.statut_compte, Utilisateur.StatutCompte.EN_ATTENTE)
        self.assertFalse(u.email_verifie)
        self.assertTrue(u.check_password(MOT_DE_PASSE))
        self.assertNotEqual(u.password, MOT_DE_PASSE)
        self.assertTrue(u.preuve_inscription.name.startswith("preuves/"))
        self.assertEqual(self.client.session["otp_user_id"], u.pk)

    def test_un_code_est_envoye_par_e_mail(self):
        self.inscrire()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ruben@test.local"])
        self.assertEqual(len(dernier_code()), 6)
        self.assertEqual(CodeOTP.objects.count(), 1)

    def test_le_code_n_est_jamais_stocke_en_clair(self):
        self.inscrire()
        self.assertNotIn(dernier_code(), CodeOTP.objects.get().code_hache)

    def test_matricule_deja_utilise_meme_ecrit_autrement(self):
        self.inscrire()
        reponse = self.inscrire(matricule="19G00078", email="autre@test.local")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("matricule", reponse.context["form"].errors)
        self.assertEqual(Utilisateur.objects.count(), 1)

    def test_e_mail_deja_utilise(self):
        self.inscrire()
        reponse = self.inscrire(matricule="20G00045", email="RUBEN@test.local")
        self.assertIn("email", reponse.context["form"].errors)
        self.assertEqual(Utilisateur.objects.count(), 1)

    def test_preuve_refusee(self):
        for nom, fichier in (
            ("format interdit", preuve("preuve.docx", b"PK\x03\x04")),
            ("faux pdf", preuve("preuve.pdf", b"ceci n'est pas un pdf")),
            ("trop gros", preuve("preuve.pdf", PDF + b"0" * (5 * 1024 * 1024))),
        ):
            with self.subTest(cas=nom):
                reponse = self.inscrire(preuve_inscription=fichier)
                self.assertIn("preuve_inscription", reponse.context["form"].errors)
                self.assertEqual(Utilisateur.objects.count(), 0)

    def test_preuve_obligatoire(self):
        reponse = self.client.post(reverse("inscription"), donnees())
        self.assertIn("preuve_inscription", reponse.context["form"].errors)
        self.assertEqual(Utilisateur.objects.count(), 0)

    def test_mots_de_passe_differents_ou_trop_simples(self):
        reponse = self.inscrire(password2="Autre-mot-de-passe-2026!")
        self.assertIn("password2", reponse.context["form"].errors)
        reponse = self.inscrire(password1="12345678", password2="12345678")
        self.assertIn("password1", reponse.context["form"].errors)
        self.assertEqual(Utilisateur.objects.count(), 0)

    def test_champs_obligatoires(self):
        for champ in ("last_name", "first_name", "email", "matricule", "niveau_promotion"):
            with self.subTest(champ=champ):
                reponse = self.inscrire(**{champ: ""})
                self.assertIn(champ, reponse.context["form"].errors)
        self.assertEqual(Utilisateur.objects.count(), 0)

    def test_un_utilisateur_connecte_est_renvoye_vers_son_espace(self):
        u = Utilisateur.objects.create_user(
            username="20G00045", email="b@test.local", password=MOT_DE_PASSE
        )
        self.client.force_login(u)
        reponse = self.client.get(reverse("inscription"))
        self.assertRedirects(reponse, reverse("espace"), fetch_redirect_response=False)

    def test_matricule_au_mauvais_format_refuse(self):
        for matricule in ("19C078", "19G0078", "19G000780", "19A00078", "19G00000", "XXG00078"):
            with self.subTest(matricule=matricule):
                reponse = self.inscrire(matricule=matricule)
                self.assertIn("matricule", reponse.context["form"].errors)
        self.assertEqual(Utilisateur.objects.count(), 0)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class CodeTests(TestCase):
    def setUp(self):
        self.client.post(
            reverse("inscription"), {**donnees(), "preuve_inscription": preuve()}
        )
        self.u = Utilisateur.objects.get(matricule="19G00078")
        self.url = reverse("saisie_code")

    def connecte(self):
        return "_auth_user_id" in self.client.session

    def test_le_bon_code_ouvre_la_session(self):
        reponse = self.client.post(self.url, {"code": dernier_code()})
        self.assertRedirects(reponse, reverse("espace"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.u.pk)
        self.u.refresh_from_db()
        self.assertTrue(self.u.email_verifie)

    def test_un_mauvais_code_est_refuse(self):
        reponse = self.client.post(self.url, {"code": mauvais_code(dernier_code())})
        self.assertContains(reponse, "Code incorrect.")
        self.assertFalse(self.connecte())

    def test_cinq_mauvais_codes_bloquent_meme_le_bon(self):
        code = dernier_code()
        for _ in range(5):
            self.client.post(self.url, {"code": mauvais_code(code)})
        reponse = self.client.post(self.url, {"code": code})
        self.assertContains(reponse, "Demandez un nouveau code")
        self.assertFalse(self.connecte())

    def test_un_code_expire_est_refuse(self):
        CodeOTP.objects.update(expiration=timezone.now() - timedelta(minutes=1))
        reponse = self.client.post(self.url, {"code": dernier_code()})
        self.assertContains(reponse, "expiré")
        self.assertFalse(self.connecte())

    def test_un_code_ne_sert_qu_une_fois(self):
        code = dernier_code()
        self.client.post(self.url, {"code": code})
        self.client.post(reverse("deconnexion"))
        self.client.post(
            reverse("connexion"), {"identifiant": "19G00078", "mot_de_passe": MOT_DE_PASSE}
        )
        reponse = self.client.post(self.url, {"code": code})
        self.assertContains(reponse, "Code incorrect.")
        self.assertFalse(self.connecte())

    def test_format_invalide_ne_consomme_pas_d_essai(self):
        for saisie in ("12345", "abcdef", "1234567"):
            self.client.post(self.url, {"code": saisie})
        self.assertEqual(CodeOTP.objects.get().tentatives, 0)

    def test_sans_inscription_ni_connexion_on_est_renvoye_vers_la_connexion(self):
        client_neuf = self.client_class()
        reponse = client_neuf.get(self.url)
        self.assertRedirects(reponse, reverse("connexion"), fetch_redirect_response=False)

    def test_renvoi_du_code_limite_a_un_par_minute(self):
        reponse = self.client.post(reverse("renvoi_code"), follow=True)
        self.assertContains(reponse, "Patientez une minute")
        self.assertEqual(len(mail.outbox), 1)

    def test_nouveau_code_invalide_l_ancien(self):
        ancien = dernier_code()
        CodeOTP.objects.update(date_creation=timezone.now() - timedelta(minutes=2))
        self.client.post(reverse("renvoi_code"))
        self.assertEqual(len(mail.outbox), 2)
        nouveau = dernier_code()
        if ancien == nouveau:
            self.skipTest("Codes identiques par hasard (une chance sur un million).")
        reponse = self.client.post(self.url, {"code": ancien})
        self.assertContains(reponse, "Code incorrect.")
        reponse = self.client.post(self.url, {"code": nouveau})
        self.assertRedirects(reponse, reverse("espace"))

    def test_la_methode_get_du_renvoi_est_refusee(self):
        self.assertEqual(self.client.get(reverse("renvoi_code")).status_code, 405)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class ValidationAutomatiqueTests(TestCase):
    def inscrire_et_verifier(self):
        self.client.post(
            reverse("inscription"), {**donnees(), "preuve_inscription": preuve()}
        )
        return self.client.post(
            reverse("saisie_code"), {"code": dernier_code()}, follow=True
        )

    def test_compte_valide_automatiquement_si_la_liste_correspond(self):
        ReferenceEtudiant.objects.create(
            nom_affiche="NGLITANG Ruben", matricule="19G00078", promotion="2019", source="Test"
        )
        reponse = self.inscrire_et_verifier()
        u = Utilisateur.objects.get(matricule="19G00078")
        self.assertEqual(u.statut_compte, Utilisateur.StatutCompte.VALIDE)
        self.assertEqual(u.methode_validation, Utilisateur.MethodeValidation.AUTOMATIQUE)
        self.assertContains(reponse, "validé automatiquement")

    def test_compte_laisse_a_l_agent_si_la_liste_ne_correspond_pas(self):
        reponse = self.inscrire_et_verifier()
        u = Utilisateur.objects.get(matricule="19G00078")
        self.assertEqual(u.statut_compte, Utilisateur.StatutCompte.EN_ATTENTE)
        self.assertContains(reponse, "contrôlé par un agent")


class ConnexionTests(TestCase):
    def setUp(self):
        self.u = Utilisateur.objects.create_user(
            username="19G00078", email="a@test.local", password=MOT_DE_PASSE,
            matricule="19G00078", first_name="Ruben", last_name="Nglitang",
        )
        self.url = reverse("connexion")

    def connecte(self):
        return "_auth_user_id" in self.client.session

    def essayer(self, identifiant="19G00078", mot_de_passe=MOT_DE_PASSE):
        return self.client.post(
            self.url, {"identifiant": identifiant, "mot_de_passe": mot_de_passe}
        )

    def test_mot_de_passe_correct_demande_un_code(self):
        reponse = self.essayer()
        self.assertRedirects(reponse, reverse("saisie_code"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(self.connecte())

    def test_parcours_complet_jusqu_a_la_session(self):
        self.essayer()
        reponse = self.client.post(reverse("saisie_code"), {"code": dernier_code()})
        self.assertRedirects(reponse, reverse("espace"))
        self.assertTrue(self.connecte())

    def test_le_matricule_est_tolerant_a_la_saisie(self):
        self.assertRedirects(self.essayer("19g-00078"), reverse("saisie_code"))

    def test_mauvais_mot_de_passe_et_identifiant_inconnu_ont_le_meme_message(self):
        message = "Identifiant ou mot de passe incorrect."
        self.assertContains(self.essayer(mot_de_passe="mauvais"), message)
        self.assertContains(self.essayer(identifiant="99Z999"), message)
        self.assertEqual(len(mail.outbox), 0)

    def test_compte_desactive_refuse(self):
        Utilisateur.objects.filter(pk=self.u.pk).update(is_active=False)
        self.assertContains(self.essayer(), "Identifiant ou mot de passe incorrect.")
        self.assertEqual(len(mail.outbox), 0)

    def test_espace_reserve_aux_connectes(self):
        reponse = self.client.get(reverse("espace"))
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(reponse["Location"].startswith(reverse("connexion")))

    def test_deconnexion_par_post_uniquement(self):
        self.client.force_login(self.u)
        self.assertEqual(self.client.get(reverse("deconnexion")).status_code, 405)
        self.assertTrue(self.connecte())
        reponse = self.client.post(reverse("deconnexion"))
        self.assertRedirects(reponse, reverse("accueil"))
        self.assertFalse(self.connecte())

    def test_un_utilisateur_connecte_n_a_pas_besoin_de_se_reconnecter(self):
        self.client.force_login(self.u)
        reponse = self.client.get(self.url)
        self.assertRedirects(reponse, reverse("espace"), fetch_redirect_response=False)