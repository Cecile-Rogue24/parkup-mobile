# Generated for the pricing engine snapshots.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("pricing", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(model_name="tarif", name="price_borne"),
        migrations.AddField(
            model_name="tarif",
            name="free_grace_minutes",
            field=models.PositiveSmallIntegerField(default=15, verbose_name="Franchise sans réservation (min)"),
        ),
    ]
