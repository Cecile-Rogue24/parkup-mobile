from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Tarif


@admin.register(Tarif)
class TarifAdmin(ModelAdmin):
    list_display = ("site", "price_standard", "price_borne", "price_vip", "day_pass", "penalty_per_hour")
