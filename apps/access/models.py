from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel
from apps.reservations.models import Reservation


class Passage(TimeStampedModel):
    """Un passage à une barrière (résultat du contrôle)."""
    class Result(models.TextChoices):
        OK = "ok", "Autorisé"
        KO = "ko", "Refusé"
        SANS_RESA = "sr", "Sans réservation"

    plate = models.CharField(max_length=12)
    reservation = models.ForeignKey(Reservation, null=True, blank=True, on_delete=models.SET_NULL, related_name="passages")
    gate = models.CharField("Barrière", max_length=40, default="Barrière Nord")
    result = models.CharField(max_length=3, choices=Result.choices)
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-created_at"]

    @property
    def badge_kind(self):
        return {"ok": "g", "ko": "r", "sr": "m"}[self.result]

class Incident(TimeStampedModel):
    class Kind(models.TextChoices):
        BARRIERE = "barriere", "Barrière bloquée"
        MAL_GARE = "mal_gare", "Véhicule mal garé"
        OCCUPEE = "occupee", "Place occupée sans réservation"
        EQUIPEMENT = "equipement", "Panne d'équipement"
        DEPASSEMENT = "depassement", "Dépassement de durée"
        AUTRE = "autre", "Autre"

    class Status(models.TextChoices):
        OUVERT = "ouvert", "Ouvert"
        EN_COURS = "en_cours", "En cours"
        RESOLU = "resolu", "Résolu"

    kind = models.CharField(max_length=12, choices=Kind.choices)
    location = models.CharField("Lieu", max_length=120)
    description = models.TextField(blank=True)
    urgent = models.BooleanField("Urgent", default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OUVERT)
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-created_at"]

    @property
    def ref(self):
        return f"INC-{self.pk:03d}"

    @property
    def badge_kind(self):
        return {"ouvert": "r", "en_cours": "o", "resolu": "g"}[self.status]
