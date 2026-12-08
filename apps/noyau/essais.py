"""Outils de test : les appels HTTP sortants (boutique -> banque, banque -> boutique) passent par un
client de test Django en mémoire. Aucun test ne touche le réseau ni le serveur de développement."""

from __future__ import annotations

from urllib.parse import urlsplit

from django.test import Client
from django.test.runner import DiscoverRunner

from . import http


class Reseau:
    """Transport en mémoire. `panne` simule une banque injoignable ; `perdre_notifications` simule
    un webhook qui n'arrive jamais (pour tester le rapprochement)."""

    def __init__(self):
        self.panne = False
        self.perdre_notifications = False
        self.appels: list[tuple[str, str]] = []

    def __call__(self, methode, url, corps, entetes):
        chemin = urlsplit(url).path
        self.appels.append((methode, chemin))
        if self.panne and chemin.startswith("/passerelle/"):
            raise http.EchecHttp("délai dépassé (simulé)")
        if self.perdre_notifications and chemin.startswith("/paiement/notification/"):
            raise http.EchecHttp("connexion perdue (simulée)")
        entetes = {k: v for k, v in entetes.items() if k.lower() not in ("content-type", "accept")}
        reponse = Client().generic(methode, chemin, data=corps or b"", content_type="application/json", headers=entetes)
        return reponse.status_code, reponse.content


class Lanceur(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        http.transport = Reseau()

    def teardown_test_environment(self, **kwargs):
        http.transport = None
        super().teardown_test_environment(**kwargs)
