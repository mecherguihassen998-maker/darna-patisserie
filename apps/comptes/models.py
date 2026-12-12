from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower

from .telephone import afficher_telephone


GROUPE_LIVREURS = "Livreurs"


class Role:
    """Un compte a un seul rôle ; chacun a son espace et n'entre pas dans celui des autres.

    - client : la boutique, son panier, ses commandes, ses paiements, ses factures ;
    - equipe : l'atelier (/atelier/) ; ne commande pas ;
    - admin : l'atelier et le back-office technique (/gestion/) ; ne commande pas ;
    - livreur : sa tournée (/livreur/), seulement les colis qu'on lui a confiés ; ne commande pas.
    """

    CLIENT = "client"
    EQUIPE = "equipe"
    ADMIN = "admin"
    LIVREUR = "livreur"
    LIBELLES = {CLIENT: "Client", EQUIPE: "Équipe de l'atelier", ADMIN: "Administrateur", LIVREUR: "Livreur"}


def normaliser_email(email: str) -> str:
    """Une adresse = un compte, quelle que soit la casse : 'Ines@Gmail.com' et 'ines@gmail.com' sont la même personne."""
    return (email or "").strip().lower()


class UtilisateurManager(BaseUserManager):
    use_in_migrations = True

    def _creer(self, email, password, **champs):
        if not email:
            raise ValueError("L'adresse e-mail est obligatoire.")
        utilisateur = self.model(email=normaliser_email(email), **champs)
        utilisateur.set_password(password)
        utilisateur.save(using=self._db)
        return utilisateur

    def create_user(self, email, password=None, **champs):
        champs.setdefault("is_staff", False)
        champs.setdefault("is_superuser", False)
        return self._creer(email, password, **champs)

    def create_superuser(self, email, password=None, **champs):
        champs.update(is_staff=True, is_superuser=True)
        return self._creer(email, password, **champs)

    def get_by_natural_key(self, email):
        return self.get(email__iexact=normaliser_email(email))


class Utilisateur(AbstractUser):
    """Client ou membre de l'équipe. On se connecte avec son adresse e-mail, pas avec un pseudonyme."""

    username = None
    email = models.EmailField("adresse e-mail", unique=True)
    telephone = models.CharField("téléphone", max_length=13, blank=True, help_text="Forme +216XXXXXXXX")

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UtilisateurManager()

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        constraints = [models.UniqueConstraint(Lower("email"), name="utilisateur_email_unique_sans_casse")]

    def __str__(self) -> str:
        return self.get_full_name() or self.email

    def save(self, *args, **kwargs):
        self.email = normaliser_email(self.email)
        super().save(*args, **kwargs)

    @property
    def role(self) -> str:
        """Le rôle découle des droits : administrateur > équipe > livreur > client (jamais deux à la fois)."""
        if self.is_superuser:
            return Role.ADMIN
        if self.is_staff:
            return Role.EQUIPE
        if not hasattr(self, "_est_livreur"):
            self._est_livreur = self.pk is not None and self.groups.filter(name=GROUPE_LIVREURS).exists()
        return Role.LIVREUR if self._est_livreur else Role.CLIENT

    @property
    def role_libelle(self) -> str:
        return Role.LIBELLES[self.role]

    @property
    def est_livreur(self) -> bool:
        """Membre du groupe « Livreurs » sans être du personnel : il ne voit que sa tournée (/livreur/)."""
        return self.is_authenticated and self.role == Role.LIVREUR

    @property
    def est_equipe(self) -> bool:
        """Personnel de l'atelier (l'administrateur en fait partie)."""
        return self.is_authenticated and self.role in (Role.EQUIPE, Role.ADMIN)

    @property
    def est_client(self) -> bool:
        """Seul un compte client passe commande, paie et voit ses factures."""
        return self.is_authenticated and self.role == Role.CLIENT

    @property
    def telephone_lisible(self) -> str:
        return afficher_telephone(self.telephone) if self.telephone else ""
