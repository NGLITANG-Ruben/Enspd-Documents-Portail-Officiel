from django.db import migrations

PIECES = (
    "Copie du quitus et des reçus de paiement des droits universitaires, "
    "certifiée par l'ENSPD."
)

# (nom, périodicité, service, délai en jours, pièces à fournir)
DOCUMENTS = [
    ("Relevé de notes", "semestre", "scolarite", 5, PIECES),
    ("Certificat de scolarité", "annee", "scolarite", 3, PIECES),
    ("Attestation de fin d'études", "fin_cycle", "scolarite", 7, PIECES),
    ("Diplôme de Licence (L3, sciences de l'ingénieur)", "fin_cycle", "scolarite", 30, PIECES),
    ("Diplôme de Master Recherche (M2)", "fin_cycle", "scolarite", 30, PIECES),
    ("Diplôme de Master Professionnel (M2)", "fin_cycle", "scolarite", 30, PIECES),
    ("Diplôme d'ingénieur (après 5 ans)", "fin_cycle", "scolarite", 30, PIECES),
    (
        "Lettre de recommandation",
        "sur_demande",
        "stages",
        7,
        PIECES + " Dossier complémentaire selon le cas.",
    ),
    (
        "Dossier de mise en stage",
        "sur_demande",
        "stages",
        7,
        PIECES + " Dossier du stage à faire signer.",
    ),
]


def charger(apps, schema_editor):
    TypeDocument = apps.get_model("catalogue", "TypeDocument")
    for ordre, (nom, periodicite, service, delai, pieces) in enumerate(DOCUMENTS, start=1):
        TypeDocument.objects.get_or_create(
            nom=nom,
            defaults={
                "periodicite": periodicite,
                "service": service,
                "delai_jours": delai,
                "pieces_requises": pieces,
                "ordre": ordre,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("catalogue", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(charger, migrations.RunPython.noop),
    ]