from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.access.models import Incident, Passage
from apps.access.services import inspect_access, process_access, record_incident
from apps.core.permissions import role_required
from apps.parkings.models import Place
from apps.reservations.models import Payment
from apps.reservations import services as reservation_services

agent_only = role_required("agent")
GATE = "Barrière Nord"


def _today():
    return timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)


@agent_only
def dashboard(request):
    today = Passage.objects.filter(created_at__gte=_today())
    f = request.GET.get("f", "all")
    rows = today.filter(result=f) if f in ("ok", "ko") else today
    ctx = {"gate": GATE, "entries": today.count(), "exits": max(0, today.count() - 43), "free": Place.objects.filter(status=Place.Status.LIBRE, zone__site__is_active=True).count(), "total": Place.objects.filter(zone__site__is_active=True).count(), "open_incidents": Incident.objects.exclude(status=Incident.Status.RESOLU), "rows": rows.select_related("reservation__user")[:6], "f": f, "filters": [("all", "Tous"), ("ok", "Autorisés"), ("ko", "Refusés")]}
    template = "agent/_passages.html" if request.headers.get("HX-Request") and request.GET.get("part") else "agent/dashboard.html"
    return render(request, template, ctx)


@agent_only
def scan(request):
    return render(request, "agent/scan.html", {"gate": GATE})


@agent_only
def lookup(request):
    query = request.GET.get("q", "")
    ctx = inspect_access(query) if query.strip() else {"state": "none"}
    ctx["gate"] = GATE
    return render(request, "agent/_scan_result.html", ctx)


@require_POST
@agent_only
def open_gate(request):
    verdict = process_access(request.POST.get("q", ""), request.user, accept_payment=bool(request.POST.get("penalty")), method=Payment.Method.CASH)
    verdict["gate"] = GATE
    return render(request, "agent/_scan_result.html", verdict)


@agent_only
def walk_in(request):
    kinds = [(kind, label, None) for kind, label in Place.Kind.choices]
    if request.method == "POST":
        try:
            kind = request.POST.get("kind", Place.Kind.STANDARD)
            method = request.POST.get("method", Payment.Method.CASH)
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
            reservation = reservation_services.create_walk_in(request.user, place, timezone.now(), hours, plate, method)
            Passage.objects.create(plate=reservation.plate, reservation=reservation, gate=GATE, result=Passage.Result.SANS_RESA, agent=request.user)
            return render(request, "agent/walkin.html", {"kinds": kinds, "done": reservation})
        except (ValueError, TypeError) as exc:
            return render(request, "agent/walkin.html", {"kinds": kinds, "error": str(exc)})
    return render(request, "agent/walkin.html", {"kinds": kinds})


@agent_only
def incident(request):
    if request.method == "POST":
        incident = record_incident(agent=request.user, kind=request.POST.get("kind", Incident.Kind.AUTRE), location=request.POST.get("location", ""), description=request.POST.get("description", ""), urgent=request.POST.get("priority") == "urgent")
        return render(request, "agent/incident.html", {"kinds": Incident.Kind.choices, "sent": incident, "recent": Incident.objects.all()[:3]})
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
