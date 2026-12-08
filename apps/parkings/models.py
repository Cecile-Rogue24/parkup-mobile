from django.db import models
from django.db.models.functions import Length


class Site(models.Model):
    name = models.CharField("Nom", max_length=80, unique=True)
    quarter = models.CharField("Quartier", max_length=80)
    city = models.CharField("Ville", max_length=80, default="Douala")
    is_active = models.BooleanField("Actif", default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def total_places(self):
        return Place.objects.filter(zone__site=self).count()

    @property
    def occupancy_pct(self):
        total = self.total_places
        if not total:
            return 0
        busy = Place.objects.filter(zone__site=self, status__in=[Place.Status.OCCUPEE, Place.Status.RESERVEE]).count()
        return round(100 * busy / total)

class Zone(models.Model):
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="zones")
    name = models.CharField("Nom", max_length=80)
    is_active = models.BooleanField("Active", default=True)
    position = models.PositiveSmallIntegerField("Ordre d'affichage", default=0)

    class Meta:
        ordering = ["site__name", "position", "name"]
        unique_together = [("site", "name")]

    def __str__(self):
        return f"{self.site} · {self.name}"

class PlaceQuerySet(models.QuerySet):
    def natural(self):
        """Tri naturel des codes (A-02 avant A-10 avant A-100)."""
        return self.annotate(code_len=Length("code")).order_by("zone__position", "code_len", "code")


class Place(models.Model):
    class Kind(models.TextChoices):
        STANDARD = "standard", "Standard"
        PMR = "pmr", "PMR"
        BORNE = "borne", "Borne électrique"
        VIP = "vip", "VIP"

    class Status(models.TextChoices):
        LIBRE = "libre", "Libre"
        RESERVEE = "reservee", "Réservée"
        OCCUPEE = "occupee", "Occupée"
        MAINTENANCE = "maintenance", "Maintenance"

    objects = PlaceQuerySet.as_manager()
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="places")
    code = models.CharField("Code", max_length=12)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.STANDARD)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.LIBRE, db_index=True)

    class Meta:
        ordering = ["zone", "code"]
        unique_together = [("zone", "code")]

    def __str__(self):
        return f"{self.code} ({self.zone})"

    @property
    def hourly_price(self):
        return self.zone.site.tarif.hourly(self.kind)

    @property
    def badge_kind(self):
        return {"libre": "g", "reservee": "o", "occupee": "r", "maintenance": "m"}[self.status]
