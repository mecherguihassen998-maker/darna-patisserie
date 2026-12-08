"""Jeux de données extrêmes pour tester la carte produit et la fiche (méthode break-ui).

Uniquement en développement (DEBUG=True), via ?donnees=pire|vide|un|mille.
Chaque valeur est plausible ou égale à la limite réelle du modèle / de l'import CSV :
nom 120 caractères, accroche 160, prix maximum 2 000 TND, poids maximum 20 kg.
Les produits ne sont pas enregistrés en base : ils passent par la même frontière
(la liste donnée au gabarit) que les vrais produits.
"""

from itertools import count, cycle

from .models import Occasion, Produit, TauxTVA, TypePatisserie

_IDENTIFIANTS = count(900_001)


def _produit(occasion: str, types: list[str], **champs) -> Produit:
    produit = Produit(
        pk=next(_IDENTIFIANTS),
        occasion=Occasion.objects.get(slug=occasion),
        taux_tva=TauxTVA.objects.get(code="patisserie"),
        actif=True,
        **champs,
    )
    produit._prefetched_objects_cache = {"types": list(TypePatisserie.objects.filter(slug__in=types))}
    return produit


def pire_cas() -> list[Produit]:
    return [
        _produit(  # nom à la limite (120), accroche à la limite (160), prix maximum, très lourd
            "fete", ["assortiment", "mlabes", "kaber-louz", "baklawa", "bjaouia", "ghraiba", "kaak-warka", "makroudh", "samsa"],
            sku="pire-nom-long",
            nom="Cinquante petites boîtes d'invités, quatre pièces chacune, avec ruban satin et carte aux prénoms des mariés à choisir",
            nom_ar="خمسون علبة صغيرة للضيوف، أربع قطع في كل علبة، مع شريط من الساتان وبطاقة بأسماء العروسين",
            accroche="Une boîte par invité, posée sur chaque assiette, avec le prénom des mariés écrit à la main sur la carte et un ruban de la couleur de votre choix.",
            prix_ttc_millimes=1_999_500, stock=3, poids_g=18_500, nb_pieces=400, conservation_jours=15,
            description=("Cinquante petites boîtes de quatre pièces, fermées d'un ruban et d'une carte à vos prénoms. " * 18).strip(),
            ingredients="Amandes, pistaches, noisettes, farine de blé, semoule, dattes, beurre, sucre, sucre glace, miel, eau de fleur d'oranger, sésame, farine de pois chiche, farine de sorgho.",
            allergenes="Fruits à coque (amandes, pistaches, noisettes), gluten (blé), lait (beurre), sésame. Traces possibles d'arachide.",
            photo="produits/introuvable.webp",
        ),
        _produit(  # nom d'un seul mot, aucun champ facultatif, dernier exemplaire
            "the", [], sku="pire-court", nom="Mlabes", nom_ar="", accroche="",
            prix_ttc_millimes=9_000, stock=1, poids_g=100, nb_pieces=None, conservation_jours=30,
            description="", ingredients="", allergenes="", photo="",
        ),
        _produit(  # épuisé, nom arabe long, photo absente
            "aid", ["kaak-warka"], sku="pire-epuise", nom="Kaak warka", nom_ar="كعك ورقة بماء الزهر من زغوان، الوصفة القديمة لجدتي زهرة",
            accroche="Les anneaux de Zaghouan.", prix_ttc_millimes=29_000, stock=0, poids_g=350, nb_pieces=14,
            conservation_jours=30, description="Une pâte fine roulée autour d'une farce d'amandes.", ingredients="Farine de blé, amandes.",
            allergenes="Fruits à coque (amandes), gluten (blé).", photo="",
        ),
        _produit(  # le plus petit prix plausible (une pièce), poids minuscule
            "visite", ["baklawa"], sku="pire-une-piece", nom="Une baklawa, à l'unité", nom_ar="بقلاوة",
            accroche="Pour goûter avant de commander le plateau.", prix_ttc_millimes=500, stock=480, poids_g=25, nb_pieces=1,
            conservation_jours=20, description="", ingredients="Amandes, pâte filo, beurre, sucre, miel.", allergenes="", photo="",
        ),
        _produit(  # mot composé long sans espace + stock faible au pluriel
            "bureau", ["ghraiba", "assortiment"], sku="pire-mot-compose",
            nom="Ghraiba pois-chiche-sorgho-amande-noisette-pistache", nom_ar="غريبة",
            accroche="Cinq farines, une boîte.", prix_ttc_millimes=27_500, stock=2, poids_g=1_000, nb_pieces=50,
            conservation_jours=21, description="Neuf recettes de ghraiba.", ingredients="", allergenes="", photo="",
        ),
    ]


def un_seul() -> list[Produit]:
    return pire_cas()[1:2]


def aucun() -> list[Produit]:
    return []


def mille() -> list[Produit]:
    modeles = list(Produit.objects.en_vente()) or pire_cas()
    copies = []
    for _, modele in zip(range(1_000), cycle(modeles)):
        copie = Produit(**{f.attname: getattr(modele, f.attname) for f in Produit._meta.concrete_fields})
        copie.pk = next(_IDENTIFIANTS)
        copie.occasion = modele.occasion
        copie._prefetched_objects_cache = {"types": list(modele.types.all())}
        copies.append(copie)
    return copies


JEUX = {"pire": pire_cas, "un": un_seul, "vide": aucun, "mille": mille}
