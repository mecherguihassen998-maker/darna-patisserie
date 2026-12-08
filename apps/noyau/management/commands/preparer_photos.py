"""Prépare les photos du site : PNG/JPG sources -> WebP en trois largeurs, chacun sous 300 Ko.

    python manage.py preparer_photos            # data/photos_sources -> static/
    python manage.py preparer_photos --source D:/mes-images

Un fichier `data/photos_sources/produits/vis-assortiment-12.png` donne :
    static/produits/vis-assortiment-12.webp       (1200 px de large)
    static/produits/vis-assortiment-12-800.webp
    static/produits/vis-assortiment-12-480.webp
Les métadonnées (EXIF, GPS) ne sont pas recopiées.
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

LARGEURS = {"": 1200, "-800": 800, "-480": 480}
POIDS_MAX = 300 * 1024
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


class Command(BaseCommand):
    help = "Convertit les photos sources en WebP responsives (1200/800/480 px, < 300 Ko)."

    def add_arguments(self, parser):
        parser.add_argument("--source", default=str(settings.BASE_DIR / "data" / "photos_sources"))
        parser.add_argument("--destination", default=str(settings.BASE_DIR / "static"))

    def handle(self, *args, source, destination, **options):
        try:
            from PIL import Image, ImageOps
        except ImportError as erreur:
            raise CommandError("Installez Pillow : python -m pip install -r requirements-dev.txt") from erreur
        source, destination = Path(source), Path(destination)
        fichiers = sorted(f for f in source.rglob("*") if f.suffix.lower() in EXTENSIONS)
        if not fichiers:
            raise CommandError(f"Aucune image dans {source}")
        for fichier in fichiers:
            relatif = fichier.relative_to(source).with_suffix("")
            with Image.open(fichier) as image:
                image = ImageOps.exif_transpose(image).convert("RGB")
                for suffixe, largeur in LARGEURS.items():
                    cible = destination / relatif.parent / f"{relatif.name}{suffixe}.webp"
                    cible.parent.mkdir(parents=True, exist_ok=True)
                    copie = image.copy()
                    if copie.width > largeur:
                        copie = copie.resize((largeur, round(copie.height * largeur / copie.width)), Image.LANCZOS)
                    qualite = self._enregistrer(copie, cible)
                    poids = cible.stat().st_size // 1024
                    self.stdout.write(f"{cible.relative_to(destination)}  {copie.width}x{copie.height}  {poids} Ko  q{qualite}")
        self.stdout.write(self.style.SUCCESS(f"{len(fichiers)} photo(s) préparée(s)."))

    @staticmethod
    def _enregistrer(image, cible: Path) -> int:
        """Baisse la qualité par paliers jusqu'à passer sous 300 Ko."""
        for qualite in (82, 75, 68, 60, 52):
            image.save(cible, "WEBP", quality=qualite, method=6)
            if cible.stat().st_size <= POIDS_MAX:
                return qualite
        return qualite
