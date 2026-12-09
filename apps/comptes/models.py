from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower

from .telephone import afficher_telephone


GROUPE_LIVREURS = "Livreurs"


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
    def est_livreur(self) -> bool:
        """Membre du groupe « Livreurs » : il ne voit que sa tournée (/livreur/), jamais l'atelier."""
        if not self.is_authenticated:
            return False
        if not hasattr(self, "_est_livreur"):
            self._est_livreur = self.groups.filter(name=GROUPE_LIVREURS).exists()
        return self._est_livreur

    @property
    def telephone_lisible(self) -> str:
        return afficher_telephone(self.telephone) if self.telephone else ""
