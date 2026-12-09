"""Crée le groupe « Livreurs » : ses membres ont accès à leur tournée (/livreur/) et à rien d'autre."""

from django.db import migrations

GROUPE = "Livreurs"


def creer(apps, schema_editor):
    apps.get_model("auth", "Group").objects.get_or_create(name=GROUPE)


def supprimer(apps, schema_editor):
    apps.get_model("auth", "Group").objects.filter(name=GROUPE).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("livraison", "0003_appelconfirmation_remisecaisse_tentativelivraison"),
    ]

    operations = [migrations.RunPython(creer, supprimer)]
