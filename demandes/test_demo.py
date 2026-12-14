import atexit
import shutil
import tempfile
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from annonces.models import Annonce
from comptes.models import Utilisateur
from comptes.outils import matricule_valide
from verification.models import ReferenceEtudiant

from .models import Demande, PieceJointe, Statut

MEDIA_TEST = tempfile.mkdtemp(prefix="enspd_demo_")
atexit.register(shutil.rmtree, MEDIA_TEST, ignore_errors=True)

MOT_DE_PASSE_DEMO = "Demo-ENSPD-2026!"


@override_settings(DEBUG=True, MEDIA_ROOT=MEDIA_TEST)
class ChargerDemoTests(TestCase):
    def lancer(self, *options):
        sortie = StringIO()
        call_command("charger_demo", *options, stdout=sortie)
        return sortie.getvalue()

    def test_refuse_hors_developpement(self):
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                self.lancer()
        self.assertEqual(Utilisateur.objects.count(), 0)

    def test_donnees_creees(self):
        self.lancer()
        R = Utilisateur.Role
        self.assertEqual(Utilisateur.objects.filter(role=R.ETUDIANT).count(), 4)
        for role in (R.AGENT_SCOLARITE, R.AGENT_STAGES, R.AGENT_AFFAIRES):
            self.assertEqual(Utilisateur.objects.filter(role=role).count(), 1)
        self.assertEqual(ReferenceEtudiant.objects.count(), 6)
        self.assertEqual(Annonce.objects.count(), 4)
        self.assertEqual(Annonce.objects.filter(epinglee=True).count(), 1)
        self.assertEqual(Demande.objects.count(), 7)
        self.assertEqual(PieceJointe.objects.count(), 7)

    def test_les_matricules_respectent_le_format(self):
        self.lancer()
        for etudiant in Utilisateur.objects.filter(role=Utilisateur.Role.ETUDIANT):
            self.assertTrue(matricule_valide(etudiant.matricule), etudiant.matricule)

    def test_le_mot_de_passe_de_demonstration_fonctionne(self):
        self.lancer()
        for identifiant in ("agent_scolarite", "agent_stages", "22G90001"):
            with self.subTest(compte=identifiant):
                self.assertTrue(
                    Utilisateur.objects.get(username=identifiant).check_password(MOT_DE_PASSE_DEMO)
                )

    def test_toutes_les_situations_sont_representees(self):
        self.lancer()
        statuts = set(Demande.objects.values_list("statut", flat=True))
        self.assertEqual(
            statuts,
            {
                Statut.SOUMISE, Statut.EN_VERIFICATION, Statut.PIECES_A_CORRIGER,
                Statut.EN_ATTENTE_SIGNATURE, Statut.PRETE_A_RETIRER, Statut.RETIREE,
            },
        )
        self.assertEqual(Demande.objects.en_retard().count(), 1)
        en_attente = Utilisateur.objects.get(username="21G90004")
        self.assertEqual(en_attente.statut_compte, Utilisateur.StatutCompte.EN_ATTENTE)
        self.assertTrue(en_attente.email_verifie)

    def test_le_code_de_retrait_est_affiche(self):
        sortie = self.lancer()
        prete = Demande.objects.get(statut=Statut.PRETE_A_RETIRER)
        self.assertIn(prete.code_retrait, sortie)
        self.assertIn(prete.numero_suivi, sortie)

    def test_deux_chargements_ne_dupliquent_rien(self):
        self.lancer()
        self.lancer()
        self.assertEqual(Utilisateur.objects.count(), 7)
        self.assertEqual(Demande.objects.count(), 7)
        self.assertEqual(Annonce.objects.count(), 4)
        self.assertEqual(ReferenceEtudiant.objects.count(), 6)

    def test_effacer_ne_touche_que_la_demonstration(self):
        reel = Utilisateur.objects.create_user(
            username="ROOT", email="root@test.local", password="Portail-ENSPD-2026!"
        )
        Annonce.objects.create(
            auteur=reel, titre="Annonce réelle", contenu="x", categorie="officielle"
        )
        self.lancer()
        self.lancer("--effacer")
        self.assertEqual(list(Utilisateur.objects.all()), [reel])
        self.assertEqual(Demande.objects.count(), 0)
        self.assertEqual(ReferenceEtudiant.objects.count(), 0)
        self.assertEqual(list(Annonce.objects.values_list("titre", flat=True)), ["Annonce réelle"])

    def test_les_agents_voient_leurs_demandes(self):
        self.lancer()
        scolarite = Demande.objects.get(
            etudiant__username="22G90001", statut=Statut.PRETE_A_RETIRER
        )
        stages = Demande.objects.get(statut=Statut.SOUMISE, type_document__nom="Lettre de recommandation")
        self.client.force_login(Utilisateur.objects.get(username="agent_scolarite"))
        page = self.client.get(reverse("agent_liste"))
        self.assertContains(page, scolarite.numero_suivi)
        self.assertNotContains(page, stages.numero_suivi)
        self.client.force_login(Utilisateur.objects.get(username="agent_stages"))
        self.assertContains(self.client.get(reverse("agent_liste")), stages.numero_suivi)

    def test_la_page_de_validation_des_inscriptions_montre_le_compte_en_attente(self):
        self.lancer()
        self.client.force_login(Utilisateur.objects.get(username="agent_scolarite"))
        page = self.client.get(reverse("inscriptions_en_attente"))
        self.assertContains(page, "Claire Etoundi")
        self.assertContains(page, "Nom proche")
