"""Moteur métier de tarification : calculs purs, snapshots et soldes."""
from datetime import datetime, time, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from django.db.models import Sum
from django.utils import timezone

from apps.parkings.models import Place
from apps.reservations.models import Payment

DOUALA = ZoneInfo("Africa/Douala")
SNAPSHOT_FIELDS = (
    "hourly_rate",
    "day_pass",
    "overstay_penalty",
    "tolerance_minutes",
    "free_grace_minutes",
)


def snapshot_from_tarif(tarif, kind=None):
    """Capture les paramètres tarifaires applicables; le snapshot n'est plus rétroactif."""
    if kind is not None:
        hourly_rate = tarif.hourly(kind)
    else:
        # Le tarif unitaire est défini par type; le type est ajouté par le service d'appel.
        hourly_rate = None
    return {
        "hourly_rate": hourly_rate,
        "day_pass": tarif.day_pass,
        "overstay_penalty": tarif.penalty_per_hour,
        "tolerance_minutes": tarif.grace_minutes,
        "free_grace_minutes": tarif.free_grace_minutes,
    }


def snapshot_for_place(place):
    tarif = place.zone.site.tarif
    snap = snapshot_from_tarif(tarif, place.kind)
    snap["place_kind"] = place.kind
    snap["site_id"] = place.zone.site_id
    snap["site_name"] = place.zone.site.name
    return snap


def _validated_duration(duration_minutes):
    if isinstance(duration_minutes, bool) or not isinstance(duration_minutes, (int, float)):
        raise ValueError("La durée doit être numérique.")
    if duration_minutes < 0:
        raise ValueError("La durée ne peut pas être négative.")
    return float(duration_minutes) * 60


def calculate_charge(kind, starts_at, duration_minutes, snapshot, *, free_grace=False):
    """Calcule le prix en découpant la session aux minuits de Douala.

    Chaque journée locale est arrondie indépendamment à l'heure entamée, puis
    plafonnée au forfait journée. La franchise éventuelle ne concerne que les
    sessions sans réservation bloquante et est déduite une seule fois au début.
    """
    if kind not in Place.Kind.values:
        raise ValueError(f"Type de place invalide : {kind}")
    if timezone.is_naive(starts_at):
        raise ValueError("La date de début doit inclure un fuseau horaire.")
    seconds = _validated_duration(duration_minutes)
    rate = snapshot.get("hourly_rate")
    if rate is None:
        raise ValueError("Le snapshot ne contient pas de tarif horaire.")
    day_pass = snapshot["day_pass"]
    free_seconds = min(seconds, snapshot["free_grace_minutes"] * 60) if free_grace else 0
    bill_start = starts_at + timedelta(seconds=free_seconds)
    bill_seconds = max(0, seconds - free_seconds)
    cursor = bill_start
    remaining = bill_seconds
    days = []

    while remaining > 0:
        local_cursor = timezone.localtime(cursor, DOUALA)
        next_midnight = datetime.combine(
            local_cursor.date() + timedelta(days=1), time.min, tzinfo=DOUALA
        )
        segment_seconds = min(remaining, (next_midnight - cursor).total_seconds())
        billable_hours = ceil(segment_seconds / 3600)
        raw_amount = billable_hours * rate
        amount = min(raw_amount, day_pass)
        days.append({
            "date": local_cursor.date().isoformat(),
            "duration_seconds": int(segment_seconds),
            "billable_hours": billable_hours,
            "hourly_rate": rate,
            "raw_amount": raw_amount,
            "day_pass": day_pass,
            "amount": amount,
        })
        remaining -= segment_seconds
        cursor += timedelta(seconds=segment_seconds)

    return {
        "total": sum(day["amount"] for day in days),
        "currency": "XAF",
        "place_kind": kind,
        "starts_at": starts_at.isoformat(),
        "duration_seconds": int(seconds),
        "free_grace_minutes_applied": int(free_seconds // 60),
        "daily_charges": days,
    }


def overstay_amount(ends_at, checked_out_at, snapshot):
    """Pénalité après la tolérance de réservation, à l'heure entamée."""
    if timezone.is_naive(ends_at) or timezone.is_naive(checked_out_at):
        raise ValueError("Les dates doivent inclure un fuseau horaire.")
    late_seconds = (checked_out_at - ends_at).total_seconds() - snapshot["tolerance_minutes"] * 60
    if late_seconds <= 0:
        return {"minutes": 0, "billable_hours": 0, "amount": 0}
    minutes = ceil(late_seconds / 60)
    hours = ceil(late_seconds / 3600)
    return {
        "minutes": minutes,
        "billable_hours": hours,
        "amount": hours * snapshot["overstay_penalty"],
    }


def paid_total(reservation):
    return reservation.payments.filter(status=Payment.Status.PAYE).aggregate(
        total=Sum("amount")
    )["total"] or 0


def exit_balance(reservation, checked_out_at):
    """Solde d'une réservation : montant réservé + pénalités - tous paiements payés."""
    snap = {field: getattr(reservation, field) for field in SNAPSHOT_FIELDS}
    overstay = overstay_amount(reservation.ends_at, checked_out_at, snap)
    gross_due = reservation.total + overstay["amount"]
    already_paid = paid_total(reservation)
    return {
        "gross_due": gross_due,
        "already_paid": already_paid,
        "balance_due": max(0, gross_due - already_paid),
        "overstay": overstay,
        "pricing_breakdown": reservation.pricing_breakdown,
    }


def walk_in_exit_balance(reservation, checked_out_at):
    """Recalcule une entrée libre sur la durée réellement stationnée et déduit les paiements."""
    snap = {field: getattr(reservation, field) for field in SNAPSHOT_FIELDS}
    actual_minutes = max(0, (checked_out_at - reservation.starts_at).total_seconds() / 60)
    charge = calculate_charge(
        reservation.pricing_breakdown.get("place_kind", reservation.place.kind),
        reservation.starts_at,
        actual_minutes,
        snap,
        free_grace=True,
    )
    already_paid = paid_total(reservation)
    return {
        "gross_due": charge["total"],
        "already_paid": already_paid,
        "balance_due": max(0, charge["total"] - already_paid),
        "overstay": {"minutes": 0, "billable_hours": 0, "amount": 0},
        "pricing_breakdown": charge,
    }


def payment_snapshot_kwargs(reservation, breakdown=None):
    return {
        **{field: getattr(reservation, field) for field in SNAPSHOT_FIELDS},
        "pricing_breakdown": breakdown if breakdown is not None else reservation.pricing_breakdown,
    }
