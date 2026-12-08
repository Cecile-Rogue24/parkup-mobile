# Generated for the pricing engine snapshots.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("pricing", "0001_initial"),
        ("reservations", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(model_name="tarif", name="price_borne"),
        migrations.AddField(
            model_name="tarif",
            name="free_grace_minutes",
            field=models.PositiveSmallIntegerField(default=15, verbose_name="Franchise sans réservation (min)"),
        ),
        *[
            migrations.AddField(
                model_name=model_name,
                name=field_name,
                field=field,
            )
            for model_name in ("reservation", "payment")
            for field_name, field in (
                ("hourly_rate", models.PositiveIntegerField(default=500, verbose_name="Tarif horaire figé (FCFA)")),
                ("day_pass", models.PositiveIntegerField(default=3000, verbose_name="Forfait journée figé (FCFA)")),
                ("overstay_penalty", models.PositiveIntegerField(default=1000, verbose_name="Pénalité horaire figée (FCFA)")),
                ("tolerance_minutes", models.PositiveSmallIntegerField(default=10, verbose_name="Tolérance figée (min)")),
                ("free_grace_minutes", models.PositiveSmallIntegerField(default=15, verbose_name="Franchise figée (min)")),
                ("pricing_breakdown", models.JSONField(blank=True, default=dict, verbose_name="Détail tarifaire")),
            )
        ],
    ]
