from datetime import timedelta

from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.access.models import Incident, Passage
from apps.core.permissions import role_required
from apps.parkings.models import Place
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
    """Règle de contrôle : réservation active et dans sa fenêtre (+ tolérance) = accès autorisé."""
    q = q.strip().upper()
    res = (Reservation.objects.filter(Q(code=q) | Q(code=q.replace("PARKUP:", "")) | Q(plate=q), status=Reservation.Status.ACTIVE)
           .select_related("place__zone__site", "user").order_by("-starts_at").first())
    if not res:
        return {"state": "ko", "reason": "Aucune réservation active pour cette plaque ou ce code.", "q": q}
    tarif = res.place.zone.site.tarif
    late = timezone.now() - res.ends_at
    if late > timedelta(minutes=tarif.grace_minutes):
        minutes = int(late.total_seconds() // 60)
        hours = -(-minutes // 60)
        return {"state": "ko", "res": res, "reason": f"Réservation expirée · dépassement de {minutes} min", "minutes": minutes, "penalty": tarif.penalty_per_hour * hours, "q": q}
    return {"state": "ok", "res": res, "q": q}

@agent_only
def lookup(request):
    """Vérifie un QR code / une plaque et renvoie le panneau de résultat (HTMX)."""
    q = request.GET.get("q", "")
    ctx = _verdict(q) if q.strip() else {"state": "none"}
    ctx["gate"] = GATE
    return render(request, "agent/_scan_result.html", ctx)

@require_POST
@agent_only
def open_gate(request):
    """Ouvre la barrière : enregistre le passage (et la pénalité éventuelle)."""
    verdict = _verdict(request.POST.get("q", ""))
    res = verdict.get("res")
    if verdict["state"] == "ko" and res and request.POST.get("penalty"):
        Payment.objects.create(reservation=res, method="cash", amount=verdict["penalty"], status="paye")
        verdict["state"] = "ok"
    Passage.objects.create(plate=res.plate if res else request.POST.get("q", "")[:12], reservation=res, gate=GATE,
                           result="ok" if verdict["state"] == "ok" else "ko", agent=request.user)
    verdict.update(opened=verdict["state"] == "ok", gate=GATE)
    return render(request, "agent/_scan_result.html", verdict)

@agent_only
def walk_in(request):
    kinds = [("standard", "Standard", 500), ("pmr", "PMR", 500), ("borne", "Borne électrique", 800)]
    if request.method == "POST":
        kind, hours, method = request.POST.get("kind", "standard"), int(request.POST.get("hours", 2)), request.POST.get("method", "cash")
        place = Place.objects.filter(kind=kind, status="libre", zone__site__is_active=True).first()
        if not place:
            return render(request, "agent/walkin.html", {"kinds": kinds, "error": "Aucune place libre de ce type."})
        total = place.zone.site.tarif.total(kind, hours)
        plate = request.POST.get("plate", "").upper()[:12]
        res = Reservation.objects.create(user=request.user, place=place, plate=plate, starts_at=timezone.now(), hours=hours, total=total, status="active")
        Payment.objects.create(reservation=res, method=method, amount=total, status="paye")
        place.status = "occupee"
        place.save(update_fields=["status"])
        Passage.objects.create(plate=plate, reservation=res, gate=GATE, result="sr", agent=request.user)
        return render(request, "agent/walkin.html", {"kinds": kinds, "done": res})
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
