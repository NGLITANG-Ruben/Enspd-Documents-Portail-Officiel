from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Envoie un e-mail d'essai pour vérifier la configuration de la messagerie."

    def add_arguments(self, parser):
        parser.add_argument("destinataire", help="Adresse qui recevra le message d'essai.")

    def handle(self, *args, **options):
        destinataire = options["destinataire"]
        try:
            envoyes = send_mail(
                subject="[ENSPD] Message d'essai",
                message="Si vous lisez ce message, la messagerie du portail fonctionne.",
                from_email=None,
                recipient_list=[destinataire],
            )
        except Exception as erreur:
            raise CommandError(f"Échec de l'envoi : {erreur}") from erreur
        self.stdout.write(f"Message d'essai envoyé à {destinataire} ({envoyes} message).")
        backend = settings.MAILERS.get("default", {}).get("BACKEND", "")
        if "console" in backend:
            self.stdout.write(
                "Mode développement : le message s'affiche dans ce terminal et n'est pas "
                "réellement envoyé. Définissez DJANGO_EMAIL_HOST pour un envoi réel."
            )
