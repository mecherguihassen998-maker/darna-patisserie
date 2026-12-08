from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.catalogue.models import Produit
from apps.catalogue.importation import FichierInvalide, RapportImport, importer_catalogue


class Command(BaseCommand):
    help = "Importe un catalogue CSV (clé : SKU). Simulation par défaut ; ajoutez --appliquer pour écrire."

    def add_arguments(self, parser):
        parser.add_argument("fichier", type=Path)
        parser.add_argument("--appliquer", action="store_true", help="Écrire en base (sinon : simulation)")
        parser.add_argument("--si-vide", action="store_true",
                            help="Ne rien faire si le catalogue contient déjà des produits (premier déploiement)")

    def handle(self, fichier: Path, appliquer: bool, si_vide: bool = False, **options):
        if si_vide and Produit.objects.exists():
            # À chaque déploiement : ne jamais écraser le stock vendu en ligne avec celui du fichier.
            self.stdout.write("Catalogue déjà présent : import ignoré.")
            return
        if not fichier.is_file():
            raise CommandError(f"Fichier introuvable : {fichier}")
        try:
            rapport = importer_catalogue(
                fichier.read_bytes(), simulation=not appliquer, nom_fichier=fichier.name, auteur="commande:importer_catalogue"
            )
        except FichierInvalide as erreur:
            raise CommandError(f"Fichier refusé : {erreur}") from erreur
        self._afficher(rapport)

    def _afficher(self, rapport: RapportImport) -> None:
        titre = "SIMULATION (rien n'a été écrit)" if rapport.simulation else "IMPORT APPLIQUÉ"
        self.stdout.write(self.style.MIGRATE_HEADING(titre))
        self.stdout.write(
            f"{rapport.lignes_lues} ligne(s) lue(s) : {len(rapport.crees)} créée(s), {len(rapport.mis_a_jour)} mise(s) à jour, "
            f"{len(rapport.inchanges)} inchangée(s), {len(rapport.rejetees)} rejetée(s)."
        )
        if rapport.colonnes_ignorees:
            self.stdout.write(self.style.WARNING(f"Colonnes ignorées : {', '.join(rapport.colonnes_ignorees)}"))
        for rejet in rapport.rejetees:
            self.stdout.write(self.style.ERROR(f"  Ligne {rejet.numero} [{rejet.sku or 'sans SKU'}]"))
            for raison in rejet.raisons:
                self.stdout.write(f"    - {raison}")
