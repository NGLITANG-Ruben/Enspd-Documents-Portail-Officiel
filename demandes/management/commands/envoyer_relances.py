from django.core.management.base import BaseCommand, CommandError

from demandes.relances import envoyer_relances


class Command(BaseCommand):
    help = "Prévient par e-mail les étudiants dont la demande n'a pas évolué depuis 7 jours."

    def add_arguments(self, parser):
        parser.add_argument(
            "--simulation",
            action="store_true",
            help="Compte les relances à envoyer sans rien envoyer ni enregistrer.",
        )

    def handle(self, *args, **options):
        bilan = envoyer_relances(simulation=options["simulation"])
        if options["simulation"]:
            self.stdout.write(
                f"Simulation : {bilan['simulees']} relance(s) seraient envoyée(s)."
            )
            return
        self.stdout.write(
            f"{bilan['envoyees']} relance(s) envoyée(s), {bilan['echecs']} échec(s)."
        )
        if bilan["echecs"]:
            raise CommandError(
                f"{bilan['echecs']} envoi(s) en échec : relancez la commande plus tard."
            )