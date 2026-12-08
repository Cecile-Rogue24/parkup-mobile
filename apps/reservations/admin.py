from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Payment, Reservation, Vehicle


@admin.register(Reservation)
class ReservationAdmin(ModelAdmin):
    list_display = ("code", "plate", "user", "place", "starts_at", "hours", "total", "status")
    list_filter = ("status",)
    search_fields = ("code", "plate", "user__username")

@admin.register(Payment)
class PaymentAdmin(ModelAdmin):
    list_display = ("reservation", "method", "amount", "status", "created_at")
    list_filter = ("method", "status")

@admin.register(Vehicle)
class VehicleAdmin(ModelAdmin):
    list_display = ("plate", "owner", "model", "is_primary")
