# Generated for configurable cancellation, no-show and tariff modifiers.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("pricing", "0002_pricing_snapshots"),
    ]

    operations = [
        migrations.AlterField(
            model_name="tarif",
            name="price_standard",
            field=models.PositiveIntegerField(default=300, verbose_name="Standard (FCFA/h)"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="cancellation_delay_hours",
            field=models.PositiveIntegerField(default=2, verbose_name="Délai annulation gratuite (h)"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="cancellation_fee_percent",
            field=models.PositiveIntegerField(default=50, verbose_name="Retenue annulation tardive (%)"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="no_show_delay_minutes",
            field=models.PositiveIntegerField(default=30, verbose_name="Délai no-show (min)"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="lost_ticket_fee",
            field=models.PositiveIntegerField(default=5000, verbose_name="Forfait ticket perdu (FCFA)"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="night_start_hour",
            field=models.PositiveSmallIntegerField(default=22, verbose_name="Début tarif nuit"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="night_end_hour",
            field=models.PositiveSmallIntegerField(default=6, verbose_name="Fin tarif nuit"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="night_rate_percent",
            field=models.PositiveIntegerField(default=0, verbose_name="Majoration nuit (%)"),
        ),
        migrations.AddField(
            model_name="tarif",
            name="weekend_rate_percent",
            field=models.PositiveIntegerField(default=0, verbose_name="Majoration week-end (%)"),
        ),
    ]
