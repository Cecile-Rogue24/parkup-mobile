"""Transactional access and parking-session transitions for agents."""
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.access.models import Incident, Passage
from apps.alerts.models import Alert
from apps.parkings.models import Place, Site
from apps.pricing.services import exit_balance, overstay_amount, payment_snapshot_kwargs, walk_in_exit_balance
from apps.reservations.models import Payment, Reservation
from apps.reservations.services import settle_exit

GATE = "Barrière Nord"


def _pricing_snapshot(reservation):
    return {
        "hourly_rate": reservation.hourly_rate,
        "day_pass": reservation.day_pass,
        "overstay_penalty": reservation.overstay_penalty,
        "tolerance_minutes": reservation.tolerance_minutes,
        "free_grace_minutes": reservation.free_grace_minutes,
    }


def _find_reservation(query):
    normalized = query.strip().upper()
    plain_code = normalized.removeprefix("PARKUP:")
    return (
        Reservation.objects.filter(
            Q(code=normalized) | Q(code=plain_code) | Q(plate=normalized),
            status=Reservation.Status.ACTIVE,
        )
        .select_related("place__zone__site", "user")
        .order_by("-starts_at")
        .first()
    )


def inspect_access(query, checked_at=None):
    checked_at = checked_at or timezone.now()
    normalized = query.strip().upper()
    reservation = _find_reservation(normalized)
    if not reservation:
        return {"state": "ko", "reason": "Aucune réservation ou session active pour cette plaque ou ce code.", "q": normalized}

    has_entered = reservation.passages.filter(result__in=(Passage.Result.OK, Passage.Result.SANS_RESA)).exists()
    if has_entered:
        is_walk_in = reservation.pricing_breakdown.get("session_type") == "walk_in"
        balance = walk_in_exit_balance(reservation, checked_at) if is_walk_in else exit_balance(reservation, checked_at)
        due = balance["balance_due"]
        return {
            "state": "ko" if due else "ok", "res": reservation, "is_exit": True,
            "reason": "Solde à régler avant la sortie." if due else "Sortie autorisée.",
            "minutes": balance["overstay"]["minutes"], "penalty": due,
            "balance": balance, "q": normalized,
        }

    if reservation.place.status == Place.Status.MAINTENANCE:
        return {"state": "ko", "res": reservation, "reason": "La place est bloquée ou en maintenance.", "q": normalized, "blocked": True}

    late = overstay_amount(reservation.ends_at, checked_at, _pricing_snapshot(reservation))
    if late["amount"]:
        balance = exit_balance(reservation, checked_at)
        return {
            "state": "ko", "res": reservation,
            "reason": f"Réservation expirée · dépassement de {late['minutes']} min",
            "minutes": late["minutes"], "penalty": balance["balance_due"], "q": normalized,
            "is_entry": True,
        }
    return {"state": "ok", "res": reservation, "is_entry": True, "q": normalized}


def _incident_alert(*, reservation, agent, reason, kind):
    site = reservation.place.zone.site if reservation else Site.objects.filter(is_active=True).first()
    if not site:
        return
    location = f"{site.name} · {reservation.place.code}" if reservation else f"{site.name} · {GATE}"
    incident_kind = Incident.Kind.DEPASSEMENT if kind == Alert.Kind.DEPASSEMENT else (Incident.Kind.OCCUPEE if kind == Alert.Kind.BLOQUEE else Incident.Kind.AUTRE)
    Incident.objects.create(kind=incident_kind, location=location, description=reason, urgent=kind in (Alert.Kind.DEPASSEMENT, Alert.Kind.BLOQUEE), reported_by=agent)
    Alert.objects.create(site=site, kind=kind, message=reason[:200], location=location)


def record_incident(agent, kind, location, description="", urgent=False):
    incident = Incident.objects.create(kind=kind, location=location, description=description, urgent=urgent, reported_by=agent)
    site = Site.objects.filter(is_active=True).first()
    if site:
        alert_kind = Alert.Kind.BLOQUEE if kind in (Incident.Kind.BARRIERE, Incident.Kind.OCCUPEE) else (Alert.Kind.DEPASSEMENT if kind == Incident.Kind.DEPASSEMENT else Alert.Kind.TECHNIQUE)
        Alert.objects.create(site=site, kind=alert_kind, message=(description or incident.get_kind_display())[:200], location=location[:120])
    return incident


@transaction.atomic
def process_access(query, agent, *, accept_payment=False, checked_at=None, method=Payment.Method.CASH):
    checked_at = checked_at or timezone.now()
    decision = inspect_access(query, checked_at)
    reservation = decision.get("res")
    if not reservation:
        Passage.objects.create(plate=query.strip().upper()[:12], reservation=None, gate=GATE, result=Passage.Result.KO, agent=agent)
        _incident_alert(reservation=None, agent=agent, reason=decision["reason"], kind=Alert.Kind.TECHNIQUE)
        return {**decision, "opened": False}

    reservation = Reservation.objects.select_for_update().select_related("place__zone__site", "user").get(pk=reservation.pk)
    decision = inspect_access(query, checked_at)
    if decision.get("is_exit"):
        due = decision["penalty"]
        if due and not accept_payment:
            Passage.objects.create(plate=reservation.plate, reservation=reservation, gate=GATE, result=Passage.Result.KO, agent=agent)
            _incident_alert(reservation=reservation, agent=agent, reason=f"Solde de sortie à régler : {due} FCFA.", kind=Alert.Kind.DEPASSEMENT if decision["balance"]["overstay"]["amount"] else Alert.Kind.TECHNIQUE)
            return {**decision, "opened": False}
        balance = settle_exit(reservation, checked_at, method)
        Passage.objects.create(plate=reservation.plate, reservation=reservation, gate=GATE, result=Passage.Result.OK, agent=agent)
        return {**decision, "state": "ok", "balance": balance, "penalty": 0, "opened": True}

    if decision["state"] != "ok" and not accept_payment:
        Passage.objects.create(plate=reservation.plate, reservation=reservation, gate=GATE, result=Passage.Result.KO, agent=agent)
        _incident_alert(reservation=reservation, agent=agent, reason=decision["reason"], kind=Alert.Kind.BLOQUEE if decision.get("blocked") else (Alert.Kind.DEPASSEMENT if decision.get("is_entry") else Alert.Kind.TECHNIQUE))
        return {**decision, "opened": False}

    if decision.get("penalty") and accept_payment:
        Payment.objects.create(reservation=reservation, method=method, amount=decision["penalty"], status=Payment.Status.PAYE, **payment_snapshot_kwargs(reservation, {**reservation.pricing_breakdown, "payment_type": "late_entry", "amount": decision["penalty"], "checked_at": checked_at.isoformat()}))
    reservation.place.status = Place.Status.OCCUPEE
    reservation.place.save(update_fields=["status"])
    Passage.objects.create(plate=reservation.plate, reservation=reservation, gate=GATE, result=Passage.Result.OK, agent=agent)
    return {**decision, "state": "ok", "opened": True}
