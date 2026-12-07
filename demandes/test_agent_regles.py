from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from comptes.models import Utilisateur

from . import services
from .droits import demandes_visibles, peut_traiter
from .models import DELAI_RELANCE_JOURS, Demande, HistoriqueStatut, Periode, Statut
from .test_parcours import avec_statut
from .tests import demande, utilisateur


def vieillir(d, jours):
    """Fait remonter la demande et son historique de `jours` jours dans le passé."""
    date = timezone.now() - timedelta(days=jours)
    Demande.objects.filter(pk=d.pk).update(date_creation=date)
    HistoriqueStatut.objects.filter(demande=d).update(date=date)


class PerimetreTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.releve = demande(self.etudiant)
        self.lettre = demande(
            self.etudiant, "Lettre de recommandation", periode=Periode.SUR_DEMANDE
        )
        self.scol = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.stages = utilisateur("AGSTAGE", Utilisateur.Role.AGENT_STAGES)
        self.admin = utilisateur("ADMIN1", Utilisateur.Role.SUPER_ADMIN)

    def pks(self, qui):
        return set(demandes_visibles(qui).values_list("pk", flat=True))

    def test_chaque_service_voit_ses_demandes(self):
        self.assertEqual(self.pks(self.scol), {self.releve.pk})
        self.assertEqual(self.pks(self.stages), {self.lettre.pk})
        self.assertEqual(self.pks(self.admin), {self.releve.pk, self.lettre.pk})

    def test_les_autres_roles_ne_voient_rien(self):
        for role, nom in (
            (Utilisateur.Role.ETUDIANT, "E1"),
            (Utilisateur.Role.AGENT_AFFAIRES, "AGAFF"),
        ):
            with self.subTest(role=role):
                self.assertEqual(self.pks(utilisateur(nom, role)), set())

    def test_peut_traiter(self):
        self.assertFalse(peut_traiter(self.etudiant, self.releve))
        self.assertTrue(peut_traiter(self.scol, self.releve))
        self.assertFalse(peut_traiter(self.scol, self.lettre))
        self.assertTrue(peut_traiter(self.stages, self.lettre))
        self.assertTrue(peut_traiter(self.admin, self.releve))


class RetardTests(TestCase):
    def setUp(self):
        self.etudiant = utilisateur("19C078")
        self.agent = utilisateur("AGSCOL", Utilisateur.Role.AGENT_SCOLARITE)
        self.n = 0

    def creer(self, statut, jours):
        self.n += 1
        d = demande(self.etudiant, annee=f"20{self.n:02d}-20{self.n + 1:02d}")
        avec_statut(d, statut)
        vieillir(d, jours)
        return d

    def en_retard(self):
        return set(Demande.objects.en_retard().values_list("pk", flat=True))

    def test_le_seuil_est_de_sept_jours(self):
        assert DELAI_RELANCE_JOURS == 7
        trop_vieille = self.creer(Statut.SOUMISE, DELAI_RELANCE_JOURS + 1)
        recente = self.creer(Statut.SOUMISE, DELAI_RELANCE_JOURS - 1)
        retard = self.en_retard()
        self.assertIn(trop_vieille.pk, retard)
        self.assertNotIn(recente.pk, retard)

    def test_seuls_les_statuts_en_attente_du_personnel_comptent(self):
        for statut in (Statut.SOUMISE, Statut.EN_VERIFICATION, Statut.EN_ATTENTE_SIGNATURE):
            with self.subTest(statut=statut):
                self.assertIn(self.creer(statut, 30).pk, self.en_retard())
        for statut in (
            Statut.PIECES_A_CORRIGER, Statut.PRETE_A_RETIRER,
            Statut.RETIREE, Statut.REJETEE, Statut.ANNULEE,
        ):
            with self.subTest(statut=statut):
                self.assertNotIn(self.creer(statut, 30).pk, self.en_retard())

    def test_un_changement_de_statut_remet_le_compteur_a_zero(self):
        d = self.creer(Statut.EN_VERIFICATION, 30)
        self.assertIn(d.pk, self.en_retard())
        services.changer_statut(d, Statut.EN_ATTENTE_SIGNATURE, self.agent)
        self.assertNotIn(d.pk, self.en_retard())

    def test_une_demande_sans_historique_se_mesure_depuis_sa_creation(self):
        d = self.creer(Statut.SOUMISE, 10)
        self.assertEqual(HistoriqueStatut.objects.filter(demande=d).count(), 0)
        self.assertIn(d.pk, self.en_retard())


class ActionsDisponiblesTests(TestCase):
    def test_boutons_proposes_selon_le_statut(self):
        attendu = {
            Statut.SOUMISE: {"prendre_en_charge"},
            Statut.EN_VERIFICATION: {"demander_correction", "valider_pieces", "rejeter"},
            Statut.PIECES_A_CORRIGER: set(),
            Statut.EN_ATTENTE_SIGNATURE: {"mettre_a_disposition", "rejeter"},
            Statut.PRETE_A_RETIRER: set(),
            Statut.RETIREE: set(),
            Statut.REJETEE: set(),
            Statut.ANNULEE: set(),
        }
        d = demande(utilisateur("19C078"))
        for statut, noms in attendu.items():
            with self.subTest(statut=statut):
                avec_statut(d, statut)
                trouves = {a["nom"] for a in services.actions_disponibles(d)}
                self.assertEqual(trouves, noms)

    def test_chaque_action_vise_une_transition_autorisee(self):
        for nom, (sources, cible, _, _) in services.ACTIONS_AGENT.items():
            for source in sources:
                with self.subTest(action=nom, source=source):
                    self.assertIn(cible, services.TRANSITIONS[source])


class CodeRetraitTests(TestCase):
    def test_normalisation(self):
        self.assertEqual(services.normaliser_code(" abcd-2345 "), "ABCD2345")
        self.assertEqual(services.normaliser_code(None), "")

    def test_le_code_genere_est_unique(self):
        existant = demande(utilisateur("19C078"))
        Demande.objects.filter(pk=existant.pk).update(code_retrait="AAAA2222")
        with mock.patch.object(
            services, "generer_code", side_effect=["AAAA2222", "BBBB3333"]
        ):
            self.assertEqual(services.generer_code_unique(), "BBBB3333")

    def test_alphabet_sans_caracteres_ambigus(self):
        for caractere in "01OI":
            self.assertNotIn(caractere, services.ALPHABET_CODE)
        self.assertEqual(len(services.generer_code()), services.LONGUEUR_CODE)