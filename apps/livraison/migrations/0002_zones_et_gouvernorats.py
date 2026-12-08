from django.db import migrations

ZONES = [
    ("Z1", "Grand Tunis", 7_000),
    ("Z2", "Côte", 9_000),
    ("Z3", "Intérieur et Sud", 12_000),
]
GOUVERNORATS = {
    "Z1": [("Tunis", "تونس"), ("Ariana", "أريانة"), ("Ben Arous", "بن عروس"), ("Manouba", "منوبة")],
    "Z2": [("Nabeul", "نابل"), ("Bizerte", "بنزرت"), ("Sousse", "سوسة"), ("Monastir", "المنستير"),
           ("Mahdia", "المهدية"), ("Sfax", "صفاقس"), ("Zaghouan", "زغوان")],
    "Z3": [("Béja", "باجة"), ("Jendouba", "جندوبة"), ("Le Kef", "الكاف"), ("Siliana", "سليانة"),
           ("Kairouan", "القيروان"), ("Kasserine", "القصرين"), ("Sidi Bouzid", "سيدي بوزيد"), ("Gafsa", "قفصة"),
           ("Tozeur", "توزر"), ("Kébili", "قبلي"), ("Gabès", "قابس"), ("Médenine", "مدنين"), ("Tataouine", "تطاوين")],
}


def creer(apps, schema_editor):
    TauxTVA = apps.get_model("catalogue", "TauxTVA")
    Zone = apps.get_model("livraison", "ZoneLivraison")
    Gouvernorat = apps.get_model("livraison", "Gouvernorat")
    taux = TauxTVA.objects.get(code="livraison")
    for code, nom, frais in ZONES:
        zone, _ = Zone.objects.update_or_create(code=code, defaults={"nom": nom, "frais_ttc_millimes": frais, "taux_tva": taux, "cod_autorise": True})
        for nom_g, nom_ar in GOUVERNORATS[code]:
            Gouvernorat.objects.update_or_create(nom=nom_g, defaults={"nom_ar": nom_ar, "zone": zone})


class Migration(migrations.Migration):
    dependencies = [("livraison", "0001_initial"), ("catalogue", "0002_taux_tva_initiaux")]
    operations = [migrations.RunPython(creer, migrations.RunPython.noop)]
