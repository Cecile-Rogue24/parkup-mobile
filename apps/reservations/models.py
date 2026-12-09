import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel
from apps.parkings.models import Place


def new_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "PKP-" + "".join(secrets.choice(alphabet) for _ in range(4)) + "-" + "".join(secrets.choice(alphabet) for _ in range(4))


class Vehicle(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vehicles")
    plate = models.CharField("Plaque", max_length=12)
    model = models.CharField("Modèle", max_length=60, blank=True)
    is_primary = models.BooleanField("Principal", default=False)

    class Meta:
        ordering = ["-is_primary", "plate"]

    def __str__(self):
        return self.plate


class Reservation(TimeStampedModel):
    class Status(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de paiement"
        ACTIVE = "active", "Active"
        TERMINEE = "terminee", "Terminée"
        ANNULEE = "annulee", "Annulée"
        EXPIREE = "expiree", "Expirée"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reservations")
    place = models.ForeignKey(Place, on_delete=models.PROTECT, related_name="reservations")
    plate = models.CharField("Plaque", max_length=12)
    starts_at = models.DateTimeField("Arrivée")
    hours = models.PositiveSmallIntegerField("Durée (h)", default=2)
    total = models.PositiveIntegerField("Total (FCFA)", default=0)
    hourly_rate = models.PositiveIntegerField("Tarif horaire figé (FCFA)", default=500)
    day_pass = models.PositiveIntegerField("Forfait journée figé (FCFA)", default=3000)
    overstay_penalty = models.PositiveIntegerField("Pénalité horaire figée (FCFA)", default=1000)
    tolerance_minutes = models.PositiveSmallIntegerField("Tolérance figée (min)", default=10)
    free_grace_minutes = models.PositiveSmallIntegerField("Franchise figée (min)", default=15)
    lost_ticket_fee = models.PositiveIntegerField("Forfait ticket perdu figé (FCFA)", default=5000)
    cancellation_delay_hours = models.PositiveIntegerField("Délai annulation gratuite figé (h)", default=2)
    cancellation_fee_percent = models.PositiveIntegerField("Retenue annulation tardive figée (%)", default=50)
    no_show_delay_minutes = models.PositiveSmallIntegerField("Délai no-show figé (min)", default=30)
    night_start_hour = models.PositiveSmallIntegerField("Début tarif nuit figé", default=22)
    night_end_hour = models.PositiveSmallIntegerField("Fin tarif nuit figée", default=6)
    night_rate_percent = models.PositiveIntegerField("Majoration nuit figée (%)", default=0)
    weekend_rate_percent = models.PositiveIntegerField("Majoration week-end figée (%)", default=0)
    pricing_breakdown = models.JSONField("Détail tarifaire", default=dict, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.EN_ATTENTE, db_index=True)
    code = models.CharField("Code de secours", max_length=12, unique=True, default=new_code)

    class Meta:
        ordering = ["-starts_at"]

    def __str__(self):
        return f"{self.code} · {self.plate}"

    @property
    def ends_at(self):
        return self.starts_at + timedelta(hours=self.hours)

    @property
    def minutes_left(self):
        return max(0, int((self.ends_at - timezone.now()).total_seconds() // 60))

    @property
    def badge_kind(self):
        return {"active": "g", "en_attente": "o", "terminee": "m", "annulee": "r", "expiree": "r"}[self.status]

    @property
    def qr_payload(self):
        return f"PARKUP:{self.code}"


class Payment(TimeStampedModel):
    class Method(models.TextChoices):
        ORANGE = "orange", "Orange Money"
        MTN = "mtn", "MTN MoMo"
        CASH = "cash", "Espèces"

    class Status(models.TextChoices):
        ATTENTE = "attente", "En attente"
        PAYE = "paye", "Payé"
        ECHEC = "echec", "Échec"

    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=10, choices=Method.choices)
    phone = models.CharField(max_length=20, blank=True)
    amount = models.PositiveIntegerField("Montant (FCFA)")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ATTENTE)
    hourly_rate = models.PositiveIntegerField("Tarif horaire figé (FCFA)", default=500)
    day_pass = models.PositiveIntegerField("Forfait journée figé (FCFA)", default=3000)
    overstay_penalty = models.PositiveIntegerField("Pénalité horaire figée (FCFA)", default=1000)
    tolerance_minutes = models.PositiveSmallIntegerField("Tolérance figée (min)", default=10)
    free_grace_minutes = models.PositiveSmallIntegerField("Franchise figée (min)", default=15)
    lost_ticket_fee = models.PositiveIntegerField("Forfait ticket perdu figé (FCFA)", default=5000)
    cancellation_delay_hours = models.PositiveIntegerField("Délai annulation gratuite figé (h)", default=2)
    cancellation_fee_percent = models.PositiveIntegerField("Retenue annulation tardive figée (%)", default=50)
    no_show_delay_minutes = models.PositiveSmallIntegerField("Délai no-show figé (min)", default=30)
    night_start_hour = models.PositiveSmallIntegerField("Début tarif nuit figé", default=22)
    night_end_hour = models.PositiveSmallIntegerField("Fin tarif nuit figée", default=6)
    night_rate_percent = models.PositiveIntegerField("Majoration nuit figée (%)", default=0)
    weekend_rate_percent = models.PositiveIntegerField("Majoration week-end figée (%)", default=0)
    pricing_breakdown = models.JSONField("Détail tarifaire", default=dict, blank=True)

    def __str__(self):
        return f"{self.get_method_display()} · {self.amount} FCFA"
