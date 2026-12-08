from django.apps import AppConfig


class PasserelleConfig(AppConfig):
    """La passerelle de paiement SIMULÉE (niveau A, « carte simulée »).

    Elle joue le rôle de la banque : sa propre page de paiement, son propre
    secret, sa propre base de transactions. La boutique ne lui parle que par
    HTTP (API + notifications signées), jamais par import Python.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.passerelle"
    verbose_name = "Passerelle de paiement (simulée)"
