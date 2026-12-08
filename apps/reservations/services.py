"""Règles métier de réservation (à tester en priorité)."""
from django.db import transaction

from apps.parkings.models import Place

from .models import Payment, Reservation


def quote(place, hours):
    """Retourne (tarif horaire, total) pour une place et une durée."""
    tarif = place.zone.site.tarif
    return tarif.hourly(place.kind), tarif.total(place.kind, hours)

@transaction.atomic
def create_reservation(user, place, starts_at, hours, plate):
    place = Place.objects.select_for_update().get(pk=place.pk)
    if place.status != Place.Status.LIBRE:
        raise ValueError("Cette place n'est plus disponible.")
    _, total = quote(place, hours)
    return Reservation.objects.create(user=user, place=place, plate=plate.upper(), starts_at=starts_at, hours=hours, total=total)

@transaction.atomic
def pay(reservation, method, phone):
    """Simule le paiement Mobile Money. TODO : brancher les API Orange Money / MTN MoMo."""
    Payment.objects.create(reservation=reservation, method=method, phone=phone, amount=reservation.total, status=Payment.Status.PAYE)
    reservation.status = Reservation.Status.ACTIVE
    reservation.save(update_fields=["status", "updated_at"])
    Place.objects.filter(pk=reservation.place_id).update(status=Place.Status.RESERVEE)
    return reservation

@transaction.atomic
def extend(reservation, hours=1):
    reservation.hours += hours
    _, total = quote(reservation.place, reservation.hours)
    reservation.total = total
    reservation.save(update_fields=["hours", "total", "updated_at"])
    return reservation

@transaction.atomic
def cancel(reservation):
    reservation.status = Reservation.Status.ANNULEE
    reservation.save(update_fields=["status", "updated_at"])
    Place.objects.filter(pk=reservation.place_id).update(status=Place.Status.LIBRE)
    return reservation
