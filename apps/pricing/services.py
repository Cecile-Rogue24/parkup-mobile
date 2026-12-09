"""Pure pricing engine for Parkup."""
from datetime import datetime, time, timedelta
from math import ceil
from zoneinfo import ZoneInfo

from django.db.models import Sum
from django.utils import timezone

from apps.parkings.models import Place
from apps.reservations.models import Payment

DOUALA = ZoneInfo("Africa/Douala")
SNAPSHOT_FIELDS = (
    "hourly_rate", "day_pass", "overstay_penalty", "tolerance_minutes",
    "free_grace_minutes", "lost_ticket_fee", "cancellation_delay_hours",
    "cancellation_fee_percent", "no_show_delay_minutes", "night_start_hour",
    "night_end_hour", "night_rate_percent", "weekend_rate_percent",
)


def snapshot_from_tarif(tarif, kind=None):
    hourly_rate = tarif.hourly(kind) if kind is not None else None
    return {
        "hourly_rate": hourly_rate,
        "day_pass": tarif.day_pass,
        "overstay_penalty": tarif.penalty_per_hour,
        "tolerance_minutes": tarif.grace_minutes,
        "free_grace_minutes": tarif.free_grace_minutes,
        "lost_ticket_fee": tarif.lost_ticket_fee,
        "cancellation_delay_hours": tarif.cancellation_delay_hours,
        "cancellation_fee_percent": tarif.cancellation_fee_percent,
        "no_show_delay_minutes": tarif.no_show_delay_minutes,
        "night_start_hour": tarif.night_start_hour,
        "night_end_hour": tarif.night_end_hour,
        "night_rate_percent": tarif.night_rate_percent,
        "weekend_rate_percent": tarif.weekend_rate_percent,
    }


def snapshot_for_place(place):
    snapshot = snapshot_from_tarif(place.zone.site.tarif, place.kind)
    snapshot.update({"place_kind": place.kind, "site_id": place.zone.site_id, "site_name": place.zone.site.name})
    return snapshot


def _is_night(local_dt, snapshot):
    hour = local_dt.hour
    start = snapshot["night_start_hour"]
    end = snapshot["night_end_hour"]
    return hour >= start if start > end else hour < end


def _segment_amount(segment_seconds, segment_start, rate, snapshot, day_pass):
    billable_hours = ceil(segment_seconds / 3600)
    cursor = timezone.localtime(segment_start, DOUALA)
    remaining = segment_seconds
    amount = 0
    modifiers = []

    while remaining > 0:
        next_hour = cursor.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        seconds = min(remaining, (next_hour - cursor).total_seconds())
        hour_rate = rate
        applied_modifiers = []
        if cursor.weekday() >= 5:
            percent = snapshot["weekend_rate_percent"]
            hour_rate += hour_rate * percent // 100
            applied_modifiers.append("weekend")
        if _is_night(cursor, snapshot):
            percent = snapshot["night_rate_percent"]
            hour_rate += hour_rate * percent // 100
            applied_modifiers.append("night")
        amount += ceil(seconds / 3600) * hour_rate
        modifiers.append({"hour": cursor.isoformat(), "hourly_rate": hour_rate, "modifiers": applied_modifiers})
        remaining -= seconds
        cursor += timedelta(seconds=seconds)

    raw_amount = amount
    return min(raw_amount, day_pass), raw_amount, billable_hours, modifiers


def _validated_duration(duration_minutes):
    if isinstance(duration_minutes, bool) or not isinstance(duration_minutes, (int, float)):
        raise ValueError("La durée doit être numérique.")
    if duration_minutes < 0:
        raise ValueError("La durée ne peut pas être négative.")
    return float(duration_minutes) * 60


def calculate_charge(kind, starts_at, duration_minutes, snapshot, *, free_grace=False):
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
    cursor = starts_at + timedelta(seconds=free_seconds)
    remaining = max(0, seconds - free_seconds)
    days = []

    while remaining > 0:
        local_cursor = timezone.localtime(cursor, DOUALA)
        next_midnight = datetime.combine(local_cursor.date() + timedelta(days=1), time.min, tzinfo=DOUALA)
        segment_seconds = min(remaining, (next_midnight - cursor).total_seconds())
        amount, raw_amount, billable_hours, modifiers = _segment_amount(segment_seconds, cursor, rate, snapshot, day_pass)
        days.append({
            "date": local_cursor.date().isoformat(), "duration_seconds": int(segment_seconds),
            "billable_hours": billable_hours, "hourly_rate": rate, "raw_amount": raw_amount,
            "day_pass": day_pass, "amount": amount, "modifiers": modifiers,
        })
        remaining -= segment_seconds
        cursor += timedelta(seconds=segment_seconds)

    return {
        "montant_fcfa": sum(day["amount"] for day in days),
        "montant": sum(day["amount"] for day in days),
        "total": sum(day["amount"] for day in days),
        "currency": "XAF", "place_kind": kind, "starts_at": starts_at.isoformat(),
        "duration_seconds": int(seconds), "free_grace_minutes_applied": int(free_seconds // 60),
        "detail_lignes": days, "daily_charges": days,
    }


def calculer_montant(session_ou_params):
    if not isinstance(session_ou_params, dict):
        raise TypeError("session_ou_params doit être un dictionnaire.")
    required = ("kind", "starts_at", "duration_minutes", "snapshot")
    if any(key not in session_ou_params for key in required):
        raise ValueError("Paramètres incomplets pour le calcul du montant.")
    return calculate_charge(
        session_ou_params["kind"], session_ou_params["starts_at"],
        session_ou_params["duration_minutes"], session_ou_params["snapshot"],
        free_grace=session_ou_params.get("free_grace", False),
    )


def overstay_amount(ends_at, checked_out_at, snapshot):
    if timezone.is_naive(ends_at) or timezone.is_naive(checked_out_at):
        raise ValueError("Les dates doivent inclure un fuseau horaire.")
    late_seconds = (checked_out_at - ends_at).total_seconds() - snapshot["tolerance_minutes"] * 60
    if late_seconds <= 0:
        return {"minutes": 0, "billable_hours": 0, "amount": 0}
    minutes = ceil(late_seconds / 60)
    hours = ceil(late_seconds / 3600)
    return {"minutes": minutes, "billable_hours": hours, "amount": hours * snapshot["overstay_penalty"]}


def calculate_lost_ticket(snapshot):
    return snapshot["lost_ticket_fee"]


def calculate_cancellation(reserved_amount, starts_at, cancelled_at, snapshot):
    if timezone.is_naive(starts_at) or timezone.is_naive(cancelled_at):
        raise ValueError("Les dates doivent inclure un fuseau horaire.")
    remaining_seconds = (starts_at - cancelled_at).total_seconds()
    if remaining_seconds >= snapshot["cancellation_delay_hours"] * 3600:
        fee = 0
    else:
        fee = reserved_amount * snapshot["cancellation_fee_percent"] // 100
    return {"fee": fee, "refund": reserved_amount - fee}


def calculate_parking_cancellation(reserved_amount):
    return {"fee": 0, "refund": reserved_amount}


def calculate_no_show(snapshot):
    return snapshot["hourly_rate"]


def paid_total(reservation):
    return reservation.payments.filter(status=Payment.Status.PAYE).aggregate(total=Sum("amount"))["total"] or 0


def exit_balance(reservation, checked_out_at):
    snap = {field: getattr(reservation, field) for field in SNAPSHOT_FIELDS if hasattr(reservation, field)}
    overstay = overstay_amount(reservation.ends_at, checked_out_at, snap)
    gross_due = reservation.total + overstay["amount"]
    already_paid = paid_total(reservation)
    return {
        "gross_due": gross_due, "already_paid": already_paid,
        "balance_due": max(0, gross_due - already_paid), "overstay": overstay,
        "pricing_breakdown": reservation.pricing_breakdown,
    }


def walk_in_exit_balance(reservation, checked_out_at):
    snap = {field: getattr(reservation, field) for field in SNAPSHOT_FIELDS if hasattr(reservation, field)}
    actual_minutes = max(0, (checked_out_at - reservation.starts_at).total_seconds() / 60)
    charge = calculate_charge(reservation.pricing_breakdown.get("place_kind", reservation.place.kind), reservation.starts_at, actual_minutes, snap, free_grace=True)
    already_paid = paid_total(reservation)
    return {
        "gross_due": charge["montant_fcfa"], "already_paid": already_paid,
        "balance_due": max(0, charge["montant_fcfa"] - already_paid),
        "overstay": {"minutes": 0, "billable_hours": 0, "amount": 0},
        "pricing_breakdown": charge,
    }


def payment_snapshot_kwargs(reservation, breakdown=None):
    return {
        **{field: getattr(reservation, field) for field in SNAPSHOT_FIELDS if hasattr(reservation, field)},
        "pricing_breakdown": breakdown if breakdown is not None else reservation.pricing_breakdown,
    }
