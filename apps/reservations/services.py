"""Transactional reservation/payment use cases backed by the pricing engine."""
from django.db import transaction
from django.utils import timezone

from apps.parkings.models import Place
from apps.pricing.services import SNAPSHOT_FIELDS, calculate_charge, exit_balance, payment_snapshot_kwargs, snapshot_for_place, walk_in_exit_balance

from .models import Payment, Reservation


def _reservation_snapshot_kwargs(snapshot):
    return {field: snapshot[field] for field in SNAPSHOT_FIELDS}


def quote(place, hours, starts_at=None, *, free_grace=False, snapshot=None):
    if isinstance(hours, bool) or not isinstance(hours, int) or hours <= 0:
        raise ValueError("La durée doit être un nombre entier d'heures positif.")
    starts_at = starts_at or timezone.now()
    snapshot = snapshot or snapshot_for_place(place)
    breakdown = calculate_charge(place.kind, starts_at, hours * 60, snapshot, free_grace=free_grace)
    return snapshot["hourly_rate"], breakdown["total"]


@transaction.atomic
def create_reservation(user, place, starts_at, hours, plate):
    place = Place.objects.select_for_update().select_related("zone__site").get(pk=place.pk)
    if place.status != Place.Status.LIBRE:
        raise ValueError("Cette place n'est plus disponible.")
    snapshot = snapshot_for_place(place)
    _, total = quote(place, hours, starts_at, snapshot=snapshot)
    breakdown = calculate_charge(place.kind, starts_at, hours * 60, snapshot)
    return Reservation.objects.create(user=user, place=place, plate=plate.strip().upper(), starts_at=starts_at, hours=hours, total=total, pricing_breakdown=breakdown, **_reservation_snapshot_kwargs(snapshot))


@transaction.atomic
def pay(reservation, method, phone):
    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if reservation.status != Reservation.Status.EN_ATTENTE:
        raise ValueError("Cette réservation n'attend pas de paiement.")
    if method not in Payment.Method.values:
        raise ValueError("Méthode de paiement invalide.")
    if reservation.payments.filter(status=Payment.Status.PAYE).exists():
        raise ValueError("Cette réservation est déjà payée.")
    Payment.objects.create(reservation=reservation, method=method, phone=phone, amount=reservation.total, status=Payment.Status.PAYE, **payment_snapshot_kwargs(reservation))
    reservation.status = Reservation.Status.ACTIVE
    reservation.save(update_fields=["status", "updated_at"])
    Place.objects.filter(pk=reservation.place_id).update(status=Place.Status.RESERVEE)
    return reservation


@transaction.atomic
def extend(reservation, hours=1, method=Payment.Method.CASH, phone=""):
    reservation = Reservation.objects.select_for_update().select_related("place__zone__site").get(pk=reservation.pk)
    if reservation.status != Reservation.Status.ACTIVE:
        raise ValueError("Seule une réservation active peut être prolongée.")
    if isinstance(hours, bool) or not isinstance(hours, int) or hours <= 0:
        raise ValueError("La prolongation doit être un nombre entier d'heures positif.")
    if method not in Payment.Method.values:
        raise ValueError("Méthode de paiement invalide.")
    snapshot = {field: getattr(reservation, field) for field in SNAPSHOT_FIELDS}
    new_hours = reservation.hours + hours
    breakdown = calculate_charge(reservation.place.kind, reservation.starts_at, new_hours * 60, snapshot)
    additional_amount = max(0, breakdown["total"] - reservation.total)
    Payment.objects.create(reservation=reservation, method=method, phone=phone, amount=additional_amount, status=Payment.Status.PAYE, **payment_snapshot_kwargs(reservation, {**breakdown, "payment_type": "extension", "previous_total": reservation.total, "additional_amount": additional_amount, "added_hours": hours}))
    reservation.hours = new_hours
    reservation.total = breakdown["total"]
    reservation.pricing_breakdown = breakdown
    reservation.save(update_fields=["hours", "total", "pricing_breakdown", "updated_at"])
    return reservation


@transaction.atomic
def create_walk_in(user, place, starts_at, hours, plate, method=Payment.Method.CASH):
    place = Place.objects.select_for_update().select_related("zone__site").get(pk=place.pk)
    if place.status != Place.Status.LIBRE:
        raise ValueError("Cette place n'est plus disponible.")
    if method not in Payment.Method.values:
        raise ValueError("Méthode de paiement invalide.")
    snapshot = snapshot_for_place(place)
    _, total = quote(place, hours, starts_at, free_grace=True, snapshot=snapshot)
    breakdown = calculate_charge(place.kind, starts_at, hours * 60, snapshot, free_grace=True)
    breakdown["session_type"] = "walk_in"
    reservation = Reservation.objects.create(user=user, place=place, plate=plate.strip().upper(), starts_at=starts_at, hours=hours, total=total, status=Reservation.Status.ACTIVE, pricing_breakdown=breakdown, **_reservation_snapshot_kwargs(snapshot))
    Payment.objects.create(reservation=reservation, method=method, amount=total, status=Payment.Status.PAYE, **payment_snapshot_kwargs(reservation))
    place.status = Place.Status.OCCUPEE
    place.save(update_fields=["status"])
    return reservation


@transaction.atomic
def settle_exit(reservation, checked_out_at=None, method=Payment.Method.CASH):
    checked_out_at = checked_out_at or timezone.now()
    reservation = Reservation.objects.select_for_update().select_related("place__zone__site").get(pk=reservation.pk)
    if reservation.status != Reservation.Status.ACTIVE:
        raise ValueError("Cette réservation/session n'est plus active.")
    is_walk_in = reservation.pricing_breakdown.get("session_type") == "walk_in"
    balance = walk_in_exit_balance(reservation, checked_out_at) if is_walk_in else exit_balance(reservation, checked_out_at)
    due = balance["balance_due"]
    if due and method not in Payment.Method.values:
        raise ValueError("Méthode de paiement invalide.")
    if due:
        breakdown = {**balance["pricing_breakdown"], "payment_type": "checkout", "gross_due": balance["gross_due"], "already_paid": balance["already_paid"], "balance_due": due, "overstay": balance["overstay"], "checked_out_at": checked_out_at.isoformat()}
        Payment.objects.create(reservation=reservation, method=method, amount=due, status=Payment.Status.PAYE, **payment_snapshot_kwargs(reservation, breakdown))
    if is_walk_in:
        reservation.total = balance["gross_due"]
        reservation.pricing_breakdown = balance["pricing_breakdown"]
    reservation.status = Reservation.Status.TERMINEE
    reservation.save(update_fields=["total", "pricing_breakdown", "status", "updated_at"])
    Place.objects.filter(pk=reservation.place_id).update(status=Place.Status.LIBRE)
    return balance


@transaction.atomic
def cancel(reservation):
    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if reservation.status not in (Reservation.Status.EN_ATTENTE, Reservation.Status.ACTIVE):
        raise ValueError("Cette réservation ne peut plus être annulée.")
    reservation.status = Reservation.Status.ANNULEE
    reservation.save(update_fields=["status", "updated_at"])
    Place.objects.filter(pk=reservation.place_id, status=Place.Status.RESERVEE).update(status=Place.Status.LIBRE)
    return reservation


@transaction.atomic
def expire_no_shows(now=None):
    from apps.access.models import Passage
    now = now or timezone.now()
    pending = Reservation.objects.select_for_update().filter(status=Reservation.Status.EN_ATTENTE, starts_at__lt=now)
    active = Reservation.objects.select_for_update().filter(status=Reservation.Status.ACTIVE, starts_at__lt=now).exclude(passages__result__in=(Passage.Result.OK, Passage.Result.SANS_RESA)).distinct()
    expired_ids = list(pending.values_list("pk", flat=True)) + list(active.values_list("pk", flat=True))
    Reservation.objects.filter(pk__in=expired_ids).update(status=Reservation.Status.EXPIREE, updated_at=now)
    Place.objects.filter(reservations__pk__in=expired_ids, status=Place.Status.RESERVEE).update(status=Place.Status.LIBRE)
    return len(expired_ids)
