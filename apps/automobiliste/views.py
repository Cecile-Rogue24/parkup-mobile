from datetime import datetime, timedelta

from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.permissions import role_required
from apps.parkings.models import Place, Site
from apps.reservations import services
from apps.reservations.models import Reservation, Vehicle
from apps.reservations.utils import qr_data_uri

auto_only = role_required("automobiliste")
DURATIONS = [(1, "1 h"), (2, "2 h"), (3, "3 h"), (4, "4 h"), (24, "Journée")]

def _htmx(request):
    return request.headers.get("HX-Request") == "true"

@auto_only
def plan(request):
    """Plan des places : filtres site / zone / type, grille des statuts (rafraîchie par HTMX)."""
    sites = Site.objects.filter(is_active=True)
    site = get_object_or_404(sites, pk=request.GET["site"]) if request.GET.get("site") else sites.first()
    zones = site.zones.filter(is_active=True)
    kind = request.GET.get("kind", "standard")
    zone = zones.filter(pk=request.GET.get("zone")).first() or next((z for z in zones if z.places.filter(kind=kind).exists()), zones.first())
    places = Place.objects.filter(zone=zone, kind=kind).natural()
    counts = {s: places.filter(status=s).count() for s in ("libre", "reservee", "occupee")}
    selected = places.filter(pk=request.GET.get("place"), status="libre").first() or places.filter(status="libre").first()
    ctx = {"sites_menu": sites, "site": site, "zone": zone, "zones": zones, "kind": kind, "kinds": Place.Kind.choices, "places": places,
           "counts": counts, "selected": selected, "free_total": Place.objects.filter(zone__site=site, status="libre").count(),
           "all_total": Place.objects.filter(zone__site=site).count(),
           "tarif": site.tarif.hourly(selected.kind) if selected else None}
    return render(request, "automobiliste/_plan_body.html" if _htmx(request) else "automobiliste/plan.html", ctx)

def _parse_start(request):
    day = request.POST.get("date") or request.GET.get("date")
    hour = request.POST.get("time") or request.GET.get("time") or "15:00"
    try:
        naive = datetime.strptime(f"{day} {hour}", "%Y-%m-%d %H:%M")
        return timezone.make_aware(naive)
    except (TypeError, ValueError):
        return timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)

@auto_only
def reserve(request, place_id):
    place = get_object_or_404(Place, pk=place_id, status="libre")
    vehicle = request.user.vehicles.first()
    hours = int(request.POST.get("hours", 2) or 2)
    if request.method == "POST":
        plate = request.POST.get("plate", "").strip()
        if plate:
            try:
                res = services.create_reservation(request.user, place, _parse_start(request), hours, plate)
                return redirect("auto:payment", pk=res.pk)
            except ValueError as exc:
                return render(request, "automobiliste/reserve.html", _reserve_ctx(place, vehicle, hours, error=str(exc)))
    return render(request, "automobiliste/reserve.html", _reserve_ctx(place, vehicle, hours))

def _reserve_ctx(place, vehicle, hours, error=None):
    start = timezone.localtime().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    rate, total = services.quote(place, hours)
    return {"place": place, "vehicle": vehicle, "hours": hours, "durations": DURATIONS, "rate": rate, "total": total,
            "start": start, "end": start + timedelta(hours=hours), "error": error}

@auto_only
def quote_view(request, place_id):
    """Recalcule coût et fin prévue quand la durée change (HTMX)."""
    place = get_object_or_404(Place, pk=place_id)
    hours = int(request.GET.get("hours", 2))
    ctx = _reserve_ctx(place, None, hours)
    ctx["start"] = _parse_start(request)
    ctx["end"] = ctx["start"] + timedelta(hours=hours)
    return render(request, "automobiliste/_quote.html", ctx)

@auto_only
def payment(request, pk):
    res = get_object_or_404(Reservation, pk=pk, user=request.user, status=Reservation.Status.EN_ATTENTE)
    if request.method == "POST":
        services.pay(res, request.POST.get("method", "orange"), request.POST.get("phone", ""))
        return redirect("auto:pass", pk=res.pk)
    return render(request, "automobiliste/payment.html", {"res": res, "methods": [("orange", "Orange Money", "OM", "background:#FF7900;color:#fff", "Paiement via votre compte Orange"), ("mtn", "MTN MoMo", "MTN", "background:#FFCC00;color:#0A0A0A", "Paiement via votre compte MTN")],
                                                          "phone": request.user.phone})

@auto_only
def pass_view(request, pk):
    res = get_object_or_404(Reservation, pk=pk, user=request.user)
    total_min = res.hours * 60
    left = res.minutes_left
    payment = res.payments.filter(status="paye").first()
    return render(request, "automobiliste/pass.html", {"res": res, "qr": qr_data_uri(res.qr_payload), "left_h": left // 60, "left_m": left % 60,
                                                       "pct": max(0, min(100, round(100 * left / total_min))) if total_min else 0, "payment": payment})

@require_POST
@auto_only
def extend_view(request, pk):
    services.extend(get_object_or_404(Reservation, pk=pk, user=request.user, status="active"))
    return redirect("auto:pass", pk=pk)

@require_POST
@auto_only
def cancel_view(request, pk):
    services.cancel(get_object_or_404(Reservation, pk=pk, user=request.user, status="active"))
    return redirect("auto:reservations")

@auto_only
def my_reservations(request):
    tab = request.GET.get("tab", "encours")
    qs = request.user.reservations.select_related("place__zone__site")
    items = qs.filter(status="active") if tab == "encours" else qs.exclude(status__in=["active", "en_attente"])[:20]
    return render(request, "automobiliste/reservations.html", {"items": items, "tab": tab})

@auto_only
def notifications(request):
    """Notifications calculées à partir des réservations (à remplacer par un modèle dédié si besoin)."""
    events = []
    for r in request.user.reservations.select_related("place__zone__site").order_by("-updated_at")[:8]:
        if r.status == "active" and 0 < r.minutes_left <= 30:
            events.append({"icon": "clock", "tint": "tint-o", "title": f"Votre stationnement se termine dans {r.minutes_left} min", "sub": f"Place {r.place.code} · {r.place.zone.site}", "when": r.ends_at, "unread": True, "link": r})
        if r.status == "active":
            events.append({"icon": "credit-card", "tint": "tint-g", "title": "Paiement confirmé", "sub": f"{r.total} FCFA", "when": r.updated_at, "unread": False})
        elif r.status == "terminee":
            events.append({"icon": "check", "tint": "", "title": "Réservation terminée", "sub": f"Place {r.place.code} · {r.place.zone.site}", "when": r.ends_at, "unread": False})
    return render(request, "automobiliste/notifications.html", {"events": events})

@auto_only
def profile(request):
    if request.method == "POST" and request.POST.get("plate"):
        Vehicle.objects.create(owner=request.user, plate=request.POST["plate"].upper(), model=request.POST.get("model", ""))
        return redirect("auto:profile")
    return render(request, "automobiliste/profile.html", {"vehicles": request.user.vehicles.all()})
