import atexit
import shutil
import tempfile
from datetime import date

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from catalogue.models import TypeDocument
from comptes.models import Utilisateur

from .forms import DemandeForm
from .models import Demande, Periode, PieceJointe, Statut, annees_academiques
from .validateurs import valider_piece

# Les fichiers créés par les tests vont dans un dossier temporaire, jamais dans fichiers_prives/.
MEDIA_TEST = tempfile.mkdtemp(prefix="enspd_tests_")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)

PDF = b"%PDF-1.4\n% fichier de test\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
MOT_DE_PASSE = "MotDePasse!12345"


def fichier(nom="quitus.pdf", contenu=PDF):
    return SimpleUploadedFile(nom, contenu)


def utilisateur(username, role=Utilisateur.Role.ETUDIANT, valide=True):
    return Utilisateur.objects.create_user(
        username=username,
        email=f"{username.lower()}@test.local",
        password=MOT_DE_PASSE,
        role=role,
        statut_compte=(
            Utilisateur.StatutCompte.VALIDE
            if valide
            else Utilisateur.StatutCompte.EN_ATTENTE
        ),
    )


def document(nom="Relevé de notes"):
    return TypeDocument.objects.get(nom=nom)


def demande(etudiant, nom_document="Relevé de notes", annee="2025-2026",
            periode=Periode.SEMESTRE_1, **extra):
    return Demande.objects.create(
        etudiant=etudiant,
        type_document=document(nom_document),
        annee_academique=annee,
        periode=periode,
        motif="Test",
        **extra,
    )


def donnees(**extra):
    base = {
        "type_document": document().pk,
        "annee_academique": "2025-2026",
        "periode": Periode.SEMESTRE_1.value,
        "motif": "Dossier de candidature",
    }
    base.update(extra)
    return base


class AnneesTests(TestCase):
    def test_apres_septembre(self):
        self.assertEqual(
            annees_academiques(3, date(2026, 12, 7)),
            ["2026-2027", "2025-2026", "2024-2025"],
        )

    def test_avant_septembre(self):
        self.assertEqual(
            annees_academiques(2, date(2026, 3, 1)), ["2025-2026", "2024-2025"]
        )


class ValidateursTests(TestCase):
    def test_pdf_valide(self):
        valider_piece(fichier("a.pdf", PDF))

    def test_png_valide(self):
        valider_piece(fichier("a.PNG", PNG))

    def test_faux_pdf_refuse(self):
        with self.assertRaises(ValidationError):
            valider_piece(fichier("a.pdf", b"ceci n'est pas un pdf"))

    def test_extension_interdite(self):
        with self.assertRaises(ValidationError):
            valider_piece(fichier("a.docx", b"PK\x03\x04"))

    def test_sans_extension(self):
        with self.assertRaises(ValidationError):
            valider_piece(fichier("quitus", PDF))

    def test_fichier_trop_gros(self):
        with self.assertRaises(ValidationError):
            valider_piece(fichier("gros.pdf", PDF + b"0" * (5 * 1024 * 1024)))


class ModeleTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")

    def test_numero_de_suivi(self):
        d = demande(self.etudiant)
        annee = timezone.localtime(d.date_creation).year
        self.assertEqual(d.numero_suivi, f"ENS-{annee}-{d.pk:05d}")

    def test_numeros_distincts(self):
        a = demande(self.etudiant)
        b = demande(self.etudiant, annee="2024-2025")
        self.assertNotEqual(a.numero_suivi, b.numero_suivi)

    def test_deux_demandes_actives_identiques_refusees(self):
        demande(self.etudiant)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                demande(self.etudiant)

    def test_nouvelle_demande_permise_apres_un_statut_final(self):
        for statut in (Statut.ANNULEE, Statut.REJETEE, Statut.RETIREE):
            with self.subTest(statut=statut):
                Demande.objects.all().delete()
                premiere = demande(self.etudiant)
                Demande.objects.filter(pk=premiere.pk).update(statut=statut)
                demande(self.etudiant)

    def test_periodes_annees_et_etudiants_differents_permis(self):
        demande(self.etudiant)
        demande(self.etudiant, periode=Periode.SEMESTRE_2)
        demande(self.etudiant, annee="2024-2025")
        demande(utilisateur("20A045"))
        self.assertEqual(Demande.objects.count(), 4)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class FormulaireTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")

    def formulaire(self, data=None, fichiers=None):
        return DemandeForm(
            data if data is not None else donnees(),
            fichiers if fichiers is not None else {"quitus": fichier()},
            etudiant=self.etudiant,
        )

    def test_demande_valide_creee_avec_sa_piece(self):
        form = self.formulaire()
        self.assertTrue(form.is_valid(), form.errors)
        d = form.enregistrer()
        self.assertEqual(d.statut, Statut.SOUMISE)
        self.assertEqual(d.periode, Periode.SEMESTRE_1)
        self.assertEqual(d.pieces.count(), 1)

    def test_quitus_obligatoire(self):
        form = self.formulaire(fichiers={})
        self.assertFalse(form.is_valid())
        self.assertIn("quitus", form.errors)

    def test_lettre_facultative_mais_enregistree(self):
        form = self.formulaire(fichiers={"quitus": fichier(), "lettre": fichier("lettre.pdf")})
        self.assertTrue(form.is_valid(), form.errors)
        d = form.enregistrer()
        categories = set(d.pieces.values_list("categorie", flat=True))
        self.assertEqual(categories, {"quitus", "lettre"})

    def test_lettre_au_mauvais_format_refusee(self):
        form = self.formulaire(
            fichiers={"quitus": fichier(), "lettre": fichier("lettre.docx", b"PK\x03\x04")}
        )
        self.assertFalse(form.is_valid())
        self.assertIn("lettre", form.errors)

    def test_semestre_obligatoire_pour_un_releve(self):
        form = self.formulaire(donnees(periode=""))
        self.assertFalse(form.is_valid())
        self.assertIn("periode", form.errors)

    def test_periode_deduite_pour_un_certificat(self):
        form = self.formulaire(
            donnees(type_document=document("Certificat de scolarité").pk, periode="")
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.enregistrer().periode, Periode.ANNEE)

    def test_doublon_refuse(self):
        demande(self.etudiant)
        form = self.formulaire()
        self.assertFalse(form.is_valid())
        self.assertIn("déjà une demande", str(form.non_field_errors()))

    def test_document_indisponible_refuse(self):
        TypeDocument.objects.filter(pk=document().pk).update(disponible=False)
        form = self.formulaire()
        self.assertFalse(form.is_valid())
        self.assertIn("type_document", form.errors)

    def test_annee_inconnue_refusee(self):
        form = self.formulaire(donnees(annee_academique="1999-2000"))
        self.assertFalse(form.is_valid())
        self.assertIn("annee_academique", form.errors)

    def test_motif_obligatoire(self):
        form = self.formulaire(donnees(motif=""))
        self.assertFalse(form.is_valid())
        self.assertIn("motif", form.errors)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class VuesEtudiantTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")

    def test_visiteur_redirige_vers_la_connexion(self):
        reponse = self.client.get(reverse("mes_demandes"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("connexion"), reponse["Location"])

    def test_agent_et_super_admin_refuses(self):
        for role, nom in (
            (Utilisateur.Role.AGENT_SCOLARITE, "AGSCOL"),
            (Utilisateur.Role.SUPER_ADMIN, "ADMIN1"),
        ):
            with self.subTest(role=role):
                self.client.force_login(utilisateur(nom, role))
                self.assertEqual(self.client.get(reverse("mes_demandes")).status_code, 403)

    def test_compte_non_valide_renvoye_vers_l_espace(self):
        self.client.force_login(utilisateur("21B112", valide=False))
        reponse = self.client.get(reverse("nouvelle_demande"))
        self.assertRedirects(reponse, reverse("espace"), fetch_redirect_response=False)
        self.client.post(reverse("nouvelle_demande"), {**donnees(), "quitus": fichier()})
        self.assertEqual(Demande.objects.count(), 0)

    def test_chacun_ne_voit_que_ses_demandes(self):
        mienne = demande(self.etudiant)
        celle_d_un_autre = demande(utilisateur("20A045"))
        self.client.force_login(self.etudiant)
        reponse = self.client.get(reverse("mes_demandes"))
        self.assertContains(reponse, mienne.numero_suivi)
        self.assertNotContains(reponse, celle_d_un_autre.numero_suivi)

    def test_page_du_formulaire(self):
        self.client.force_login(self.etudiant)
        self.assertContains(self.client.get(reverse("nouvelle_demande")), "Quitus")

    def test_creation_d_une_demande(self):
        self.client.force_login(self.etudiant)
        reponse = self.client.post(
            reverse("nouvelle_demande"), {**donnees(), "quitus": fichier()}
        )
        d = Demande.objects.get()
        self.assertRedirects(reponse, reverse("demande_detail", args=[d.pk]))
        self.assertEqual(d.etudiant, self.etudiant)
        self.assertEqual(d.pieces.count(), 1)

    def test_doublon_via_la_vue(self):
        demande(self.etudiant)
        self.client.force_login(self.etudiant)
        reponse = self.client.post(
            reverse("nouvelle_demande"), {**donnees(), "quitus": fichier()}
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "déjà une demande")
        self.assertEqual(Demande.objects.count(), 1)


@override_settings(MEDIA_ROOT=MEDIA_TEST)
class DetailEtPiecesTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.autre = utilisateur("20A045")
        self.agent_scol = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.agent_stages = utilisateur("AGSTAGE", Utilisateur.Role.AGENT_STAGES)
        self.admin = utilisateur("ADMIN1", Utilisateur.Role.SUPER_ADMIN)
        self.releve = demande(self.etudiant)
        self.lettre = demande(
            self.etudiant, "Lettre de recommandation", periode=Periode.SUR_DEMANDE
        )
        self.piece = PieceJointe.objects.create(
            demande=self.releve,
            categorie=PieceJointe.Categorie.QUITUS,
            fichier=fichier(),
            nom_original="quitus.pdf",
        )

    def code(self, qui, nom_url, pk):
        self.client.force_login(qui)
        return self.client.get(reverse(nom_url, args=[pk])).status_code

    def test_visiteur_redirige(self):
        reponse = self.client.get(reverse("demande_detail", args=[self.releve.pk]))
        self.assertEqual(reponse.status_code, 302)

    def test_proprietaire_voit_sa_demande(self):
        self.assertEqual(self.code(self.etudiant, "demande_detail", self.releve.pk), 200)

    def test_autre_etudiant_recoit_404(self):
        self.assertEqual(self.code(self.autre, "demande_detail", self.releve.pk), 404)
        self.assertEqual(self.code(self.autre, "piece_jointe", self.piece.pk), 404)

    def test_chaque_agent_voit_uniquement_son_service(self):
        self.assertEqual(self.code(self.agent_scol, "demande_detail", self.releve.pk), 200)
        self.assertEqual(self.code(self.agent_stages, "demande_detail", self.releve.pk), 404)
        self.assertEqual(self.code(self.agent_stages, "demande_detail", self.lettre.pk), 200)
        self.assertEqual(self.code(self.agent_scol, "demande_detail", self.lettre.pk), 404)
        self.assertEqual(self.code(self.admin, "demande_detail", self.releve.pk), 200)
        self.assertEqual(self.code(self.admin, "demande_detail", self.lettre.pk), 200)

    def test_telechargement_de_la_piece(self):
        for qui in (self.etudiant, self.agent_scol):
            with self.subTest(qui=qui.username):
                self.client.force_login(qui)
                reponse = self.client.get(reverse("piece_jointe", args=[self.piece.pk]))
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(b"".join(reponse.streaming_content), PDF)

    def test_piece_refusee_aux_autres(self):
        self.assertEqual(self.code(self.agent_stages, "piece_jointe", self.piece.pk), 404)
        self.client.logout()
        reponse = self.client.get(reverse("piece_jointe", args=[self.piece.pk]))
        self.assertEqual(reponse.status_code, 302)

    def test_nom_de_stockage_aleatoire(self):
        self.assertTrue(self.piece.fichier.name.startswith("pieces/"))
        self.assertNotIn("quitus", self.piece.fichier.name)


class AdminTests(TestCase):
    def test_liste_des_demandes_dans_l_administration(self):
        racine = Utilisateur.objects.create_superuser(
            username="ROOT", email="root@test.local", password=MOT_DE_PASSE
        )
        self.client.force_login(racine)
        reponse = self.client.get(reverse("admin:demandes_demande_changelist"))
        self.assertEqual(reponse.status_code, 200)