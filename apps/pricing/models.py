from django.db import models

from apps.parkings.models import Place, Site


class Tarif(models.Model):
    """Grille tarifaire configurable d'un site (FCFA)."""

    site = models.OneToOneField(Site, on_delete=models.CASCADE, related_name="tarif")
    price_standard = models.PositiveIntegerField("Standard (FCFA/h)", default=300)
    price_pmr = models.PositiveIntegerField("PMR (FCFA/h)", default=500)
    price_vip = models.PositiveIntegerField("VIP (FCFA/h)", default=1000)
    day_pass = models.PositiveIntegerField("Forfait journée (FCFA)", default=3000)
    penalty_per_hour = models.PositiveIntegerField("Pénalité de dépassement (FCFA/h)", default=1000)
    grace_minutes = models.PositiveIntegerField("Tolérance réservation (min)", default=10)
    free_grace_minutes = models.PositiveIntegerField("Franchise sans réservation (min)", default=15)

    cancellation_delay_hours = models.PositiveIntegerField("Délai annulation gratuite (h)", default=2)
    cancellation_fee_percent = models.PositiveIntegerField("Retenue annulation tardive (%)", default=50)
    no_show_delay_minutes = models.PositiveIntegerField("Délai no-show (min)", default=30)
    lost_ticket_fee = models.PositiveIntegerField("Forfait ticket perdu (FCFA)", default=5000)

    night_start_hour = models.PositiveSmallIntegerField("Début tarif nuit", default=22)
    night_end_hour = models.PositiveSmallIntegerField("Fin tarif nuit", default=6)
    night_rate_percent = models.PositiveIntegerField("Majoration nuit (%)", default=0)
    weekend_rate_percent = models.PositiveIntegerField("Majoration week-end (%)", default=0)

    def clean(self):
        super().clean()
        if self.night_start_hour > 23 or self.night_end_hour > 23:
            raise ValueError("Les heures de nuit doivent être comprises entre 0 et 23.")

    def hourly(self, kind):
        try:
            return {
                Place.Kind.STANDARD: self.price_standard,
                Place.Kind.PMR: self.price_pmr,
                Place.Kind.VIP: self.price_vip,
            }[kind]
        except KeyError as exc:
            raise ValueError(f"Type de place non tarifé : {kind}") from exc

    def total(self, kind, hours):
        """Compatibilité historique : calcul depuis minuit à Douala."""
        if isinstance(hours, bool) or not isinstance(hours, int) or hours <= 0:
            raise ValueError("La durée doit être un nombre entier d'heures positif.")
        from django.utils import timezone
        from datetime import timedelta

        from .services import calculate_charge, snapshot_from_tarif

        starts_at = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
        return calculate_charge(kind, starts_at, hours * 60, snapshot_from_tarif(self, kind))["total"]


def calculate_total(tarif, kind, starts_at, duration_minutes, *, free_grace=False):
    from .services import calculate_charge, snapshot_from_tarif

    return calculate_charge(
        kind,
        starts_at,
        duration_minutes,
        snapshot_from_tarif(tarif, kind),
        free_grace=free_grace,
    )
