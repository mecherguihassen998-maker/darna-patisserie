"""Référentiels du catalogue : les occasions (catégorie principale) et les types de pâtisserie (filtres).

L'import CSV refuse une ligne dont l'occasion ou le type n'existe pas ici :
on n'invente pas de catégorie par une faute de frappe dans un fichier.
Les noms arabes sont à faire relire par un locuteur natif avant la mise en ligne.
"""

from django.db import migrations

OCCASIONS = [
    ("visite", "Pour une visite", "للزيارة", "Le coffret qu'on tend sur le pas de la porte.", 1),
    ("aid", "Pour l'Aïd", "للعيد", "Les plateaux qui font le tour de la famille.", 2),
    ("fete", "Fiançailles et mariages", "للخطوبة والأعراس", "Pour les grands jours et les longues tables.", 3),
    ("bureau", "Pour le bureau", "للمكتب", "De quoi dire merci à toute une équipe.", 4),
    ("the", "À l'heure du thé", "وقت التاي", "Une boîte pour soi, à côté du thé à la menthe.", 5),
]

TYPES = [
    ("baklawa", "Baklawa", "بقلاوة"),
    ("makroudh", "Makroudh", "مقروض"),
    ("kaak-warka", "Kaak warka", "كعك ورقة"),
    ("ghraiba", "Ghraiba", "غريبة"),
    ("mlabes", "Mlabes", "ملبّس"),
    ("bjaouia", "Bjaouia", "بجاوية"),
    ("samsa", "Samsa", "صمصة"),
    ("kaber-louz", "Kaber louz", "كعبر لوز"),
    ("assortiment", "Assortiment", "تشكيلة"),
]


def creer(apps, schema_editor):
    Occasion = apps.get_model("catalogue", "Occasion")
    TypePatisserie = apps.get_model("catalogue", "TypePatisserie")
    for slug, nom, nom_ar, accroche, ordre in OCCASIONS:
        Occasion.objects.update_or_create(slug=slug, defaults={"nom": nom, "nom_ar": nom_ar, "accroche": accroche, "ordre": ordre})
    for slug, nom, nom_ar in TYPES:
        TypePatisserie.objects.update_or_create(slug=slug, defaults={"nom": nom, "nom_ar": nom_ar})


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0002_taux_tva_initiaux")]
    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
