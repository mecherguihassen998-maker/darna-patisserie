"""Service de stock : réservations atomiques, jamais de stock négatif.

Principe (DDIA, « write skew » et « lost update ») : on ne fait JAMAIS
« lire le stock en Python, vérifier, puis écrire ». Deux acheteurs liraient
tous les deux « 1 en stock » et vendraient deux fois le dernier coffret.

À la place, chaque opération est un seul UPDATE conditionnel :

    UPDATE produit SET stock = stock - q, stock_reserve = stock_reserve + q
    WHERE id = :id AND stock >= q

La base exécute cette ligne de façon atomique et verrouille la ligne : si
deux transactions arrivent en même temps sur le dernier article, la seconde
attend la première, puis sa condition « stock >= q » est fausse -> 0 ligne
modifiée -> StockInsuffisant. Exactement un acheteur réussit.

Les lignes sont traitées dans l'ordre des identifiants produit pour qu'aucun
interblocage (deadlock) ne soit possible entre deux paniers multi-produits.
Ces fonctions doivent être appelées dans une transaction (transaction.atomic) :
si la 3e ligne d'un panier échoue, les 2 premières réservations sont annulées.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from django.db import transaction
from django.db.models import F

from .models import Produit

Lignes = Iterable[tuple[int, int]]  # (produit_id, quantité)


class StockInsuffisant(Exception):
    def __init__(self, produit: Produit, demande: int):
        self.produit, self.demande, self.disponible = produit, demande, produit.stock
        super().__init__(f"{produit.nom} : {demande} demandé(s), {produit.stock} disponible(s)")


class IncoherenceStock(Exception):
    """Une réservation à consommer ou à libérer n'existe pas : bug ou double traitement."""


def _regrouper(lignes: Lignes) -> list[tuple[int, int]]:
    total = Counter()
    for produit_id, quantite in lignes:
        if quantite <= 0:
            raise ValueError("La quantité doit être strictement positive.")
        total[produit_id] += quantite
    return sorted(total.items())  # ordre stable = pas d'interblocage


def _exiger_transaction() -> None:
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Les opérations de stock doivent s'exécuter dans transaction.atomic().")


def reserver(lignes: Lignes) -> None:
    _exiger_transaction()
    for produit_id, quantite in _regrouper(lignes):
        modifie = Produit.objects.filter(pk=produit_id, actif=True, stock__gte=quantite).update(
            stock=F("stock") - quantite, stock_reserve=F("stock_reserve") + quantite
        )
        if modifie != 1:
            raise StockInsuffisant(Produit.objects.get(pk=produit_id), quantite)


def consommer(lignes: Lignes) -> None:
    """Paiement confirmé (carte) ou livraison encaissée (COD) : la réservation sort définitivement."""
    _exiger_transaction()
    for produit_id, quantite in _regrouper(lignes):
        modifie = Produit.objects.filter(pk=produit_id, stock_reserve__gte=quantite).update(
            stock_reserve=F("stock_reserve") - quantite
        )
        if modifie != 1:
            raise IncoherenceStock(f"Produit {produit_id} : réservation absente pour {quantite}")


def liberer(lignes: Lignes) -> None:
    """Expiration, annulation, refus : la réservation retourne au disponible."""
    _exiger_transaction()
    for produit_id, quantite in _regrouper(lignes):
        modifie = Produit.objects.filter(pk=produit_id, stock_reserve__gte=quantite).update(
            stock=F("stock") + quantite, stock_reserve=F("stock_reserve") - quantite
        )
        if modifie != 1:
            raise IncoherenceStock(f"Produit {produit_id} : rien à libérer pour {quantite}")


def remettre_en_stock(lignes: Lignes) -> None:
    """Retour d'un coffret déjà sorti du stock, revenu scellé et intact."""
    _exiger_transaction()
    for produit_id, quantite in _regrouper(lignes):
        Produit.objects.filter(pk=produit_id).update(stock=F("stock") + quantite)
