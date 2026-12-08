"""Écrit un extrait lisible du journal des paiements (livrable : docs/JOURNAL_PAIEMENT.md)."""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.noyau.argent import Montant
from apps.paiement.models import JournalPaiement


class Command(BaseCommand):
    help = "Extrait du journal des paiements en Markdown (aucun numéro de carte, aucun secret : il n'y en a pas)."

    def add_arguments(self, parser):
        parser.add_argument("--nombre", type=int, default=40)
        parser.add_argument("--sortie", default=str(Path(settings.BASE_DIR) / "docs" / "JOURNAL_PAIEMENT.md"))

    def handle(self, *args, **options):
        entrees = list(JournalPaiement.objects.all()[: options["nombre"]])
        lignes = [
            "# Journal des paiements — extrait",
            "",
            f"> Généré le {timezone.localtime():%d/%m/%Y à %H:%M} par `python manage.py extraire_journal_paiement`.",
            "> Une ligne par notification reçue (ou par rapprochement), acceptée ou rejetée. Le journal ne contient",
            "> jamais de numéro de carte, ni de secret, ni la signature : seulement l'identifiant de l'événement,",
            "> la référence, le montant reçu, le résultat et un code de motif.",
            "",
            "| Reçue le | Source | Événement | Référence | Type | Montant reçu | Résultat | Motif | Statut après |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for e in entrees:
            montant = str(Montant(e.montant)) if e.montant is not None else "—"
            lignes.append(
                f"| {timezone.localtime(e.recu_le):%d/%m %H:%M:%S} | {e.source} | `{e.evenement_id or '—'}` | {e.reference or '—'} "
                f"| {e.type or '—'} | {montant} | {e.get_resultat_display()} | `{e.motif}` | {e.statut_commande_libelle or '—'} |"
            )
        lignes += [
            "",
            "## Codes de motif",
            "",
            "| Code | Sens |",
            "|---|---|",
            "| `paiement_accepte` | Signature, référence, paiement, montant et devise vérifiés : commande Payée, stock sorti, facture émise. |",
            "| `paiement_refuse` | La banque a refusé la carte : la commande reste Validée jusqu'à la fin du délai. |",
            "| `deja_traite` | Même événement reçu une deuxième fois (rejeu) : rien ne change. |",
            "| `commande_deja_payee` | La commande était déjà payée (autre notification ou rapprochement). |",
            "| `paiement_tardif_reactive` / `paiement_tardif_rembourse` | Paiement reçu après expiration : réactivée si stock, sinon remboursée. |",
            "| `commande_annulee_a_rembourser` | Paiement reçu pour une commande annulée : remboursement à faire. |",
            "| `signature_absente` / `signature_invalide` / `horodatage_hors_delai` | Rejet ; l'appelant reçoit seulement « Requête refusée. ». |",
            "| `reference_inconnue` / `paiement_inconnu` / `montant_incorrect` / `devise_incorrecte` | Rejet après signature valide. |",
            "",
        ]
        Path(options["sortie"]).write_text("\n".join(lignes), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"{len(entrees)} ligne(s) écrites dans {options['sortie']}"))
