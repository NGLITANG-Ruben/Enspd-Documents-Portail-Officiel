from io import StringIO
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase


class TesterEmailTests(TestCase):
    def test_envoi_du_message_d_essai(self):
        sortie = StringIO()
        call_command("tester_email", "ruben@test.local", stdout=sortie)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ruben@test.local"])
        self.assertIn("essai", mail.outbox[0].subject)
        self.assertIn("ruben@test.local", sortie.getvalue())

    def test_un_echec_d_envoi_est_signale(self):
        with mock.patch(
            "comptes.management.commands.tester_email.send_mail",
            side_effect=OSError("connexion refusée"),
        ):
            with self.assertRaises(CommandError) as contexte:
                call_command("tester_email", "ruben@test.local", stdout=StringIO())
        self.assertIn("Échec", str(contexte.exception))
        self.assertEqual(len(mail.outbox), 0)
