from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Utilisateur Parkup. Le rôle détermine l'interface affichée après connexion."""

    class Role(models.TextChoices):
        AUTOMOBILISTE = "automobiliste", "Automobiliste"
        AGENT = "agent", "Agent de contrôle"
        EXPLOITANT = "exploitant", "Exploitant"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.AUTOMOBILISTE)
    phone = models.CharField("Téléphone", max_length=20, blank=True)

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    @property
    def initials(self):
        parts = self.display_name.split()
        return "".join(p[0] for p in parts[:2]).upper() or "?"

    @property
    def home_url_name(self):
        return {"automobiliste": "auto:plan", "agent": "agent:dashboard", "exploitant": "exploitant:dashboard"}[self.role]
