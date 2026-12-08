from django.db import models

from apps.parkings.models import Place, Site


class Tarif(models.Model):
    """Grille tarifaire d'un site (FCFA)."""
    site = models.OneToOneField(Site, on_delete=models.CASCADE, related_name="tarif")
    price_standard = models.PositiveIntegerField("Standard (FCFA/h)", default=500)
    price_pmr = models.PositiveIntegerField("PMR (FCFA/h)", default=500)
    price_borne = models.PositiveIntegerField("Borne électrique (FCFA/h)", default=800)
    price_vip = models.PositiveIntegerField("VIP (FCFA/h)", default=1000)
    day_pass = models.PositiveIntegerField("Forfait journée (FCFA)", default=3000)
    penalty_per_hour = models.PositiveIntegerField("Pénalité de dépassement (FCFA/h)", default=1000)
    grace_minutes = models.PositiveIntegerField("Tolérance (min)", default=10)

    def __str__(self):
        return f"Tarifs · {self.site}"

    def hourly(self, kind):
        return {Place.Kind.STANDARD: self.price_standard, Place.Kind.PMR: self.price_pmr,
                Place.Kind.BORNE: self.price_borne, Place.Kind.VIP: self.price_vip}[kind]

    def total(self, kind, hours):
        """Coût d'un stationnement. 24 h = forfait journée."""
        return self.day_pass if hours >= 24 else self.hourly(kind) * hours
