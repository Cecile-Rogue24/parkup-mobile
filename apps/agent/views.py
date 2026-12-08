from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.access.models import Incident, Passage
from apps.core.permissions import role_required
from apps.parkings.models import Place
from apps.pricing.services import exit_balance, overstay_amount, walk_in_exit_balance
from apps.reservations import services as reservation_services
from apps.reservations.models import Payment, Reservation

agent_only = role_required("agent")
GATE = "Barrière Nord"


def _today():
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


@agent_only
def dashboard(request):
    today = Passage.objects.filter(created_at__gte=_today())
    f = request.GET.get("f", "all")
    rows = today.filter(result=f) if f in ("ok", "ko") else today
    ctx = {"gate": GATE, "entries": today.count(), "exits": max(0, today.count() - 43), "free": Place.objects.filter(status="libre", zone__site__is_active=True).count(),
           "total": Place.objects.filter(zone__site__is_active=True).count(), "open_incidents": Incident.objects.exclude(status="resolu"),
           "rows": rows.select_related("reservation__user")[:6], "f": f, "filters": [("all", "Tous"), ("ok", "Autorisés"), ("ko", "Refusés")]}
    return render(request, "agent/_passages.html" if request.headers.get("HX-Request") and request.GET.get("part") else "agent/dashboard.html", ctx)


@agent_only
def scan(request):
    return render(request, "agent/scan.html", {"gate": GATE})


def _verdict(q):
    """Vérifie ticket/entrée et calcule le solde avec le snapshot de la session."""
    q = q.strip().upper()
    res = (Reservation.objects.filter(Q(code=q) | Q(code=q.replace("PARKUP:", "")) | Q(plate=q), status=Reservation.Status.ACTIVE)
           .select_related("place__zone__site", "user").order_by("-starts_at").first())
    if not res:
        return {"state": "ko", "reason": "Aucune réservation active pour cette plaque ou ce code.", "q": q}
    previous_entry = Passage.objects.filter(reservation=res, result__in=("ok", "sr")).exists()
    if previous_entry:
        now = timezone.now()
        balance = walk_in_exit_balance(res, now) if res.pricing_breakdown.get("session_type") == "walk_in" else exit_balance(res, now)
        return {
            "state": "ko" if balance["balance_due"] else "ok",
            "res": res,
            "is_exit": True,
            "reason": "Solde à régler avant la sortie." if balance["balance_due"] else "Sortie autorisée.",
            "minutes": balance["overstay"]["minutes"],
            "penalty": balance["balance_due"],
            "balance": balance,
            "q": q,
        }
    now = timezone.now()
    late = overstay_amount(res.ends_at, now, {field: getattr(res, field) for field in (
        "hourly_rate", "day_pass", "overstay_penalty", "tolerance_minutes", "free_grace_minutes"
    )})
    if late["amount"]:
        balance = exit_balance(res, now)
        return {"state": "ko", "res": res, "reason": f"Réservation expirée · dépassement de {late['minutes']} min",
                "minutes": late["minutes"], "penalty": balance["balance_due"], "q": q}
    return {"state": "ok", "res": res, "q": q}


@agent_only
def lookup(request):
    q = request.GET.get("q", "")
    ctx = _verdict(q) if q.strip() else {"state": "none"}
    ctx["gate"] = GATE
    return render(request, "agent/_scan_result.html", ctx)


@require_POST
@agent_only
def open_gate(request):
    """Enregistre une entrée ou règle le solde et clôture une session à la sortie."""
    with transaction.atomic():
        verdict = _verdict(request.POST.get("q", ""))
        res = verdict.get("res")
        if verdict.get("is_exit"):
            if verdict["penalty"] == 0 or request.POST.get("penalty"):
                reservation_services.settle_exit(res, timezone.now(), Payment.Method.CASH)
                verdict["state"] = "ok"
                verdict["opened"] = True
            else:
                verdict["state"] = "ko"
                verdict["opened"] = False
        else:
            Passage.objects.create(plate=res.plate if res else request.POST.get("q", "")[:12], reservation=res, gate=GATE,
                                   result="ok" if verdict["state"] == "ok" else "ko", agent=request.user)
            verdict["opened"] = verdict["state"] == "ok"
        if verdict.get("is_exit"):
            Passage.objects.create(plate=res.plate, reservation=res, gate=GATE, result="ok" if verdict["opened"] else "ko", agent=request.user)
        verdict.update(gate=GATE)
    return render(request, "agent/_scan_result.html", verdict)


@agent_only
def walk_in(request):
    kinds = [(kind, label, None) for kind, label in Place.Kind.choices]
    if request.method == "POST":
        kind = request.POST.get("kind", Place.Kind.STANDARD)
        method = request.POST.get("method", Payment.Method.CASH)
        try:
            hours = int(request.POST.get("hours", 2))
            if hours not in (1, 2, 3, 4, 24):
                raise ValueError("Durée non autorisée.")
            if kind not in Place.Kind.values:
                raise ValueError("Type de place invalide.")
            plate = request.POST.get("plate", "").strip().upper()
            if not plate:
                raise ValueError("La plaque est obligatoire.")
            place = Place.objects.filter(kind=kind, status=Place.Status.LIBRE, zone__site__is_active=True).select_related("zone__site").first()
            if not place:
                return render(request, "agent/walkin.html", {"kinds": kinds, "error": "Aucune place libre de ce type."})
            res = reservation_services.create_walk_in(request.user, place, timezone.now(), hours, plate, method)
            Passage.objects.create(plate=res.plate, reservation=res, gate=GATE, result="sr", agent=request.user)
            return render(request, "agent/walkin.html", {"kinds": kinds, "done": res})
        except (ValueError, TypeError) as exc:
            return render(request, "agent/walkin.html", {"kinds": kinds, "error": str(exc)})
    return render(request, "agent/walkin.html", {"kinds": kinds})


@agent_only
def incident(request):
    if request.method == "POST":
        inc = Incident.objects.create(kind=request.POST.get("kind", "autre"), location=request.POST.get("location", ""), description=request.POST.get("description", ""),
                                      urgent=request.POST.get("priority") == "urgent", reported_by=request.user)
        return render(request, "agent/incident.html", {"kinds": Incident.Kind.choices, "sent": inc, "recent": Incident.objects.all()[:3]})
    return render(request, "agent/incident.html", {"kinds": Incident.Kind.choices, "recent": Incident.objects.all()[:3]})


@agent_only
def history(request):
    f = request.GET.get("f", "all")
    qs = Passage.objects.filter(created_at__gte=_today()).select_related("reservation__user")
    if f in ("ok", "ko", "sr"):
        qs = qs.filter(result=f)
    if request.GET.get("q"):
        qs = qs.filter(plate__icontains=request.GET["q"])
    today = Passage.objects.filter(created_at__gte=_today())
    stats = {"total": today.count(), "ok": today.filter(result="ok").count(), "ko": today.filter(result="ko").count(), "sr": today.filter(result="sr").count()}
    return render(request, "agent/history.html", {"rows": qs[:40], "f": f, "stats": stats, "filters": [("all", "Tous"), ("ok", "Autorisés"), ("ko", "Refusés"), ("sr", "Sans réservation")]})
