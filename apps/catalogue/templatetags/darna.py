from django import template

from apps.comptes.telephone import afficher_telephone
from apps.noyau.argent import Montant

register = template.Library()


@register.filter
def tnd(millimes) -> str:
    """12500 -> '12,500 TND'. Jamais tronqué, jamais arrondi."""
    return Montant(int(millimes)).en_texte()


@register.filter
def poids(grammes) -> str:
    """380 -> '380 g' ; 1500 -> '1,5 kg' ; 6000 -> '6 kg'."""
    grammes = int(grammes)
    if grammes < 1000:
        return f"{grammes} g"
    kilos = f"{grammes / 1000:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{kilos} kg"


@register.filter
def telephone(normalise) -> str:
    """'+21622123456' -> '+216 22 123 456'."""
    return afficher_telephone(normalise) if normalise else ""


@register.filter
def taux(points_de_base) -> str:
    """700 -> '7 %', 1900 -> '19 %', 1250 -> '12,5 %' (taux de TVA en points de base)."""
    pb = int(points_de_base)
    texte = f"{pb // 100}" if pb % 100 == 0 else f"{pb / 100:.2f}".rstrip("0").replace(".", ",")
    return f"{texte} %"


@register.simple_tag
def accord(nombre, singulier, pluriel):
    """Accord en nombre : '1 coffret', '0 coffret', '2 coffrets' (en français, 0 et 1 sont au singulier)."""
    nombre = int(nombre)
    chiffres = f"{nombre:,}".replace(",", " ")  # 1 000 avec une espace fine insécable
    return f"{chiffres} {singulier if abs(nombre) < 2 else pluriel}"


LARGEURS_PHOTO = (480, 800)  # + la version pleine (1200 px), produites par `manage.py preparer_photos`


@register.inclusion_tag("_photo.html")
def photo(chemin, alt="", sizes="100vw", largeur=1200, hauteur=1200, chargement="lazy", repli="", repli_ar=False):
    """Une photo WebP responsive si le fichier existe, sinon une étiquette écrite à la main (`repli`).

    Les variantes `-480.webp` et `-800.webp` sont ajoutées au srcset quand elles existent.
    """
    from django.contrib.staticfiles import finders
    from django.templatetags.static import static

    if not chemin or not finders.find(chemin):
        return {"repli": repli or alt, "repli_ar": repli_ar}
    base = chemin.removesuffix(".webp")
    sources = [f"{static(f'{base}-{l}.webp')} {l}w" for l in LARGEURS_PHOTO if finders.find(f"{base}-{l}.webp")]
    sources.append(f"{static(chemin)} {largeur}w")
    return {"src": static(chemin), "srcset": ", ".join(sources), "alt": alt, "sizes": sizes,
            "largeur": largeur, "hauteur": hauteur, "chargement": chargement}
