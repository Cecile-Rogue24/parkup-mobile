# Snapshot the full tariff configuration on reservations and their payments.
from django.db import migrations, models


SNAPSHOT_FIELDS = (
    ("lost_ticket_fee", models.PositiveIntegerField(default=5000, verbose_name="Forfait ticket perdu figé (FCFA)")),
    ("cancellation_delay_hours", models.PositiveIntegerField(default=2, verbose_name="Délai annulation gratuite figé (h)")),
    ("cancellation_fee_percent", models.PositiveIntegerField(default=50, verbose_name="Retenue annulation tardive figée (%)")),
    ("no_show_delay_minutes", models.PositiveSmallIntegerField(default=30, verbose_name="Délai no-show figé (min)")),
    ("night_start_hour", models.PositiveSmallIntegerField(default=22, verbose_name="Début tarif nuit figé")),
    ("night_end_hour", models.PositiveSmallIntegerField(default=6, verbose_name="Fin tarif nuit figée")),
    ("night_rate_percent", models.PositiveIntegerField(default=0, verbose_name="Majoration nuit figée (%)")),
    ("weekend_rate_percent", models.PositiveIntegerField(default=0, verbose_name="Majoration week-end figée (%)")),
)


class Migration(migrations.Migration):
    dependencies = [
        ("pricing", "0003_tarif_configurable_rules"),
        ("reservations", "0002_pricing_snapshots"),
    ]

    operations = [
        migrations.AddField(model_name=model_name, name=name, field=field)
        for model_name in ("reservation", "payment")
        for name, field in SNAPSHOT_FIELDS
    ]
