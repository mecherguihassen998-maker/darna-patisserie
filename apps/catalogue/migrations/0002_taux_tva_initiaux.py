from django.db import migrations

TAUX = [
    ("patisserie", "Pâtisseries", 700),
    ("livraison", "Service de livraison", 1900),
]


def creer(apps, schema_editor):
    TauxTVA = apps.get_model("catalogue", "TauxTVA")
    for code, libelle, taux in TAUX:
        TauxTVA.objects.update_or_create(code=code, defaults={"libelle": libelle, "taux_pb": taux})


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0001_initial")]
    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
