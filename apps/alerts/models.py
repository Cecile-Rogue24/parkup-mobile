from django.db import models

from apps.core.models import TimeStampedModel
from apps.parkings.models import Site


class Alert(TimeStampedModel):
    class Kind(models.TextChoices):
        DEPASSEMENT = "depassement", "Dépassement"
        BLOQUEE = "bloquee", "Place bloquée"
        TECHNIQUE = "technique", "Technique"

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="alerts")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    message = models.CharField(max_length=200)
    location = models.CharField(max_length=120, blank=True)
    handled = models.BooleanField("Traitée", default=False)

    class Meta:
        ordering = ["handled", "-created_at"]

    @property
    def badge_kind(self):
        return {"depassement": "o", "bloquee": "r", "technique": "m"}[self.kind]
