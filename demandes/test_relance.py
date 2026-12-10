from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from comptes.models import Utilisateur

from .models import Demande, Statut
from .relances import envoyer_relances
from .services import changer_statut
from .test_agent_regles import vieillir
from .test_parcours import avec_statut
from .tests import demande, utilisateur


class RelanceBase(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.n = 0

    def creer(self, statut=Statut.SOUMISE, jours=10, etudiant=None):
        self.n += 1
        d = demande(etudiant or self.etudiant, annee=f"20{self.n:02d}-20{self.n + 1:02d}")
        avec_statut(d, statut)
        vieillir(d, jours)
        return d

    def relances(self):
        return [m for m in mail.outbox if "attend toujours" in m.subject]

    def recharger(self, d):
        d.refresh_from_db()
        return d


class RelanceTests(RelanceBase):
    def test_une_demande_en_retard_est_relancee(self):
        d = self.creer()
        bilan = envoyer_relances()
        self.assertEqual(bilan, {"envoyees": 1, "echecs": 0, "simulees": 0})
        self.assertEqual(len(self.relances()), 1)
        self.assertEqual(self.relances()[0].to, [self.etudiant.email])
        self.assertIsNotNone(self.recharger(d).date_relance)

    def test_pas_de_double_envoi(self):
        self.creer()
        envoyer_relances()
        bilan = envoyer_relances()
        self.assertEqual(bilan["envoyees"], 0)
        self.assertEqual(len(self.relances()), 1)

    def test_les_trois_statuts_en_attente_du_personnel_sont_relances(self):
        for statut in (Statut.SOUMISE, Statut.EN_VERIFICATION, Statut.EN_ATTENTE_SIGNATURE):
            self.creer(statut)
        self.assertEqual(envoyer_relances()["envoyees"], 3)

    def test_demandes_recentes_ou_en_attente_de_l_etudiant_ignorees(self):
        self.creer(Statut.SOUMISE, jours=3)
        for statut in (
            Statut.PIECES_A_CORRIGER, Statut.PRETE_A_RETIRER,
            Statut.RETIREE, Statut.REJETEE, Statut.ANNULEE,
        ):
            self.creer(statut, jours=30)
        self.assertEqual(envoyer_relances()["envoyees"], 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_nouvelle_relance_apres_un_changement_de_statut(self):
        d = self.creer(Statut.EN_VERIFICATION)
        envoyer_relances()
        with self.captureOnCommitCallbacks(execute=True):
            changer_statut(d, Statut.EN_ATTENTE_SIGNATURE, self.agent)
        self.assertEqual(envoyer_relances()["envoyees"], 0)
        plus_tard = timezone.now() + timedelta(days=8)
        self.assertEqual(envoyer_relances(maintenant=plus_tard)["envoyees"], 1)
        self.assertEqual(envoyer_relances(maintenant=plus_tard)["envoyees"], 0)
        self.assertEqual(len(self.relances()), 2)

    def test_la_relance_ne_remet_pas_le_compteur_a_zero(self):
        d = self.creer()
        envoyer_relances()
        self.assertIn(d.pk, set(Demande.objects.en_retard().values_list("pk", flat=True)))

    def test_compte_desactive_ignore(self):
        Utilisateur.objects.filter(pk=self.etudiant.pk).update(is_active=False)
        self.creer()
        self.assertEqual(envoyer_relances()["envoyees"], 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_chaque_etudiant_recoit_son_message(self):
        autre = utilisateur("20A045")
        self.creer()
        self.creer(etudiant=autre)
        envoyer_relances()
        destinataires = sorted(m.to[0] for m in self.relances())
        self.assertEqual(destinataires, sorted([self.etudiant.email, autre.email]))

    def test_contenu_du_message(self):
        d = self.creer(jours=10)
        Demande.objects.filter(pk=d.pk).update(code_retrait="ABCD2345")
        envoyer_relances()
        message = self.relances()[0]
        self.assertIn(d.numero_suivi, message.subject)
        self.assertIn(d.numero_suivi, message.body)
        self.assertIn("10 jours", message.body)
        self.assertIn("scolarité", message.body)
        self.assertIn(f"/demandes/{d.pk}/", message.body)
        self.assertNotIn("ABCD2345", message.body)


class PanneEtSimulationTests(RelanceBase):
    def test_une_panne_d_envoi_est_reessayee_a_la_prochaine_execution(self):
        d = self.creer()
        with mock.patch("demandes.notifications.send_mail", side_effect=OSError("smtp")):
            with self.assertLogs("demandes.notifications", level="ERROR"):
                bilan = envoyer_relances()
        self.assertEqual(bilan, {"envoyees": 0, "echecs": 1, "simulees": 0})
        self.assertIsNone(self.recharger(d).date_relance)
        self.assertEqual(envoyer_relances()["envoyees"], 1)
        self.assertEqual(len(self.relances()), 1)

    def test_la_simulation_n_envoie_et_n_enregistre_rien(self):
        d = self.creer()
        bilan = envoyer_relances(simulation=True)
        self.assertEqual(bilan, {"envoyees": 0, "echecs": 0, "simulees": 1})
        self.assertEqual(len(mail.outbox), 0)
        self.assertIsNone(self.recharger(d).date_relance)


class CommandeTests(RelanceBase):
    def lancer(self, *options):
        sortie = StringIO()
        call_command("envoyer_relances", *options, stdout=sortie)
        return sortie.getvalue()

    def test_la_commande_envoie_les_relances(self):
        self.creer()
        self.assertIn("1 relance(s) envoyée(s), 0 échec(s).", self.lancer())
        self.assertEqual(len(self.relances()), 1)
        self.assertIn("0 relance(s) envoyée(s)", self.lancer())

    def test_option_simulation(self):
        self.creer()
        self.assertIn("Simulation : 1 relance(s) seraient envoyée(s).", self.lancer("--simulation"))
        self.assertEqual(len(mail.outbox), 0)

    def test_un_echec_donne_une_erreur_pour_le_planificateur(self):
        self.creer()
        with mock.patch("demandes.notifications.send_mail", side_effect=OSError("smtp")):
            with self.assertLogs("demandes.notifications", level="ERROR"):
                with self.assertRaises(CommandError):
                    self.lancer()