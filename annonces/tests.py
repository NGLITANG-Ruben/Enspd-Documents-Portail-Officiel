from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from comptes.models import Utilisateur

from .droits import categories_autorisees, peut_gerer
from .models import Annonce, Categorie, Like

MOT_DE_PASSE = "MotDePasse!12345"
R = Utilisateur.Role


def utilisateur(username, role=R.ETUDIANT, valide=True):
    return Utilisateur.objects.create_user(
        username=username,
        email=f"{username.lower()}@test.local",
        password=MOT_DE_PASSE,
        role=role,
        statut_compte=(
            Utilisateur.StatutCompte.VALIDE if valide else Utilisateur.StatutCompte.EN_ATTENTE
        ),
    )


def annonce(auteur=None, **extra):
    donnees = {
        "titre": "Relevés disponibles",
        "contenu": "Les relevés sont à la porte 12.",
        "categorie": Categorie.RETRAIT,
    }
    donnees.update(extra)
    return Annonce.objects.create(auteur=auteur, **donnees)


def formulaire(**extra):
    donnees = {
        "titre": "Quitus à signer",
        "categorie": "retrait",
        "service": "Scolarité",
        "lieu": "Porte 12",
        "contenu": "Les quitus sont signés à la porte 12.",
    }
    donnees.update(extra)
    return donnees


class ModeleTests(TestCase):
    def test_ordre_epinglees_puis_plus_recentes(self):
        ancienne = annonce(titre="Ancienne épinglée", epinglee=True)
        Annonce.objects.filter(pk=ancienne.pk).update(
            date_publication=timezone.now() - timedelta(days=10)
        )
        annonce(titre="A")
        annonce(titre="B")
        attendu = ["Ancienne épinglée", "B", "A"]
        self.assertEqual(list(Annonce.objects.values_list("titre", flat=True)), attendu)
        avec_likes = Annonce.objects.pour(utilisateur("19C078"))
        self.assertEqual([a.titre for a in avec_likes], attendu)

    def test_une_annonce_archivee_perd_son_epinglage(self):
        a = annonce(epinglee=True)
        a.archivee = True
        a.save()
        a.refresh_from_db()
        self.assertFalse(a.epinglee)

    def test_un_seul_like_par_utilisateur_et_annonce(self):
        a, u = annonce(), utilisateur("19C078")
        Like.objects.create(annonce=a, utilisateur=u)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(annonce=a, utilisateur=u)

    def test_actives_et_archivees(self):
        en_ligne = annonce(titre="En ligne")
        rangee = annonce(titre="Rangée", archivee=True)
        self.assertEqual(list(Annonce.objects.actives()), [en_ligne])
        self.assertEqual(list(Annonce.objects.archivees()), [rangee])

    def test_le_compteur_de_partages_part_de_zero(self):
        self.assertEqual(annonce().nb_partages, 0)

    def test_nombre_de_likes_et_indicateur_par_utilisateur(self):
        a = annonce()
        u1, u2, u3 = utilisateur("E1"), utilisateur("E2"), utilisateur("E3")
        Like.objects.create(annonce=a, utilisateur=u1)
        Like.objects.create(annonce=a, utilisateur=u2)
        vue_u1 = Annonce.objects.pour(u1).get(pk=a.pk)
        vue_u3 = Annonce.objects.pour(u3).get(pk=a.pk)
        self.assertEqual((vue_u1.nb_likes, vue_u1.aime), (2, True))
        self.assertEqual((vue_u3.nb_likes, vue_u3.aime), (2, False))


class DroitsTests(TestCase):
    def test_categories_par_role(self):
        attendu = {
            R.ETUDIANT: set(),
            R.AGENT_SCOLARITE: {"retrait"},
            R.AGENT_STAGES: {"stages", "retrait"},
            R.AGENT_AFFAIRES: {"officielle", "concours"},
            R.SUPER_ADMIN: {"officielle", "retrait", "stages", "concours"},
        }
        for role, categories in attendu.items():
            with self.subTest(role=role.value):
                u = utilisateur(f"U_{role.value}", role)
                self.assertEqual(set(categories_autorisees(u)), categories)

    def test_peut_gerer(self):
        a = annonce(categorie=Categorie.OFFICIELLE)
        self.assertTrue(peut_gerer(utilisateur("AFF", R.AGENT_AFFAIRES), a))
        self.assertTrue(peut_gerer(utilisateur("ADM", R.SUPER_ADMIN), a))
        self.assertFalse(peut_gerer(utilisateur("SCOL", R.AGENT_SCOLARITE), a))
        self.assertFalse(peut_gerer(utilisateur("E1"), a))


class AdministrationTests(TestCase):
    def test_liste_dans_l_administration(self):
        racine = Utilisateur.objects.create_superuser(
            username="ROOT", email="root@test.local", password=MOT_DE_PASSE
        )
        annonce()
        self.client.force_login(racine)
        reponse = self.client.get(reverse("admin:annonces_annonce_changelist"))
        self.assertEqual(reponse.status_code, 200)