from datetime import datetime, timedelta

from django.conf import settings
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.permissions import role_required
from apps.parkings.models import Place, Site
from apps.pricing.services import calculate_charge, snapshot_for_place
from apps.reservations import services
from apps.reservations.models import Payment, Reservation, Vehicle
from apps.reservations.utils import qr_data_uri

auto_only = role_required("automobiliste")
DURATIONS = [(1, "1 h"), (2, "2 h"), (3, "3 h"), (4, "4 h"), (24, "Journée")]
ALLOWED_HOURS = {hours for hours, _ in DURATIONS}


def _htmx(request):
    return request.headers.get("HX-Request") == "true"


def service_worker(request):
    response = FileResponse(
        (settings.BASE_DIR / "static" / "service-worker.js").open("rb"),
        content_type="application/javascript",
    )
    response["Cache-Control"] = "no-cache"
    return response


@auto_only
def plan(request):
    sites = Site.objects.filter(is_active=True)
    site = get_object_or_404(sites, pk=request.GET["site"]) if request.GET.get("site") else sites.first()
    if site is None:
        return render(request, "automobiliste/plan.html", {
            "sites_menu": sites, "site": None, "zones": [], "zone": None,
            "places": [], "kinds": Place.Kind.choices, "kind": Place.Kind.STANDARD,
            "counts": {}, "selected": None, "free_total": 0, "all_total": 0, "tarif": None,
        })
    zones = site.zones.filter(is_active=True)
    kind = request.GET.get("kind", Place.Kind.STANDARD)
    if kind not in Place.Kind.values:
        kind = Place.Kind.STANDARD
    zone = zones.filter(pk=request.GET.get("zone")).first() or next(
        (z for z in zones if z.places.filter(kind=kind).exists()), zones.first()
    )
    places = Place.objects.filter(zone=zone, kind=kind).natural() if zone else Place.objects.none()
    counts = {status: places.filter(status=status).count() for status in Place.Status.values}
    selected = places.filter(pk=request.GET.get("place"), status=Place.Status.LIBRE).first() or places.filter(status=Place.Status.LIBRE).first()
    ctx = {
        "sites_menu": sites, "site": site, "zone": zone, "zones": zones, "kind": kind,
        "kinds": Place.Kind.choices, "places": places, "counts": counts, "selected": selected,
        "free_total": Place.objects.filter(zone__site=site, status=Place.Status.LIBRE).count(),
        "all_total": Place.objects.filter(zone__site=site).count(),
        "tarif": site.tarif.hourly(selected.kind) if selected else None,
    }
    return render(request, "automobiliste/_plan_body.html" if _htmx(request) else "automobiliste/plan.html", ctx)


def _parse_start(request):
    day = request.POST.get("date") or request.GET.get("date")
    hour = request.POST.get("time") or request.GET.get("time") or "15:00"
    try:
        naive = datetime.strptime(f"{day} {hour}", "%Y-%m-%d %H:%M")
        return timezone.make_aware(naive, timezone.get_current_timezone())
    except (TypeError, ValueError):
        return timezone.localtime().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)


def _reserve_ctx(place, vehicle, hours, starts_at=None, error=None):
    if hours not in ALLOWED_HOURS:
        hours = 2
    starts_at = starts_at or (timezone.localtime().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
    snapshot = snapshot_for_place(place)
    breakdown = calculate_charge(place.kind, starts_at, hours * 60, snapshot)
    return {
        "place": place, "vehicle": vehicle, "hours": hours, "durations": DURATIONS,
        "rate": snapshot["hourly_rate"], "total": breakdown["total"], "breakdown": breakdown,
        "start": starts_at, "end": starts_at + timedelta(hours=hours), "error": error,
    }


@auto_only
def reserve(request, place_id):
    place = get_object_or_404(Place, pk=place_id, status=Place.Status.LIBRE)
    vehicle = request.user.vehicles.first()
    try:
        hours = int(request.POST.get("hours", 2) or 2)
    except (TypeError, ValueError):
        hours = 2
    starts_at = _parse_start(request)
    if request.method == "POST":
        plate = request.POST.get("plate", "").strip()
        if not plate:
            return render(request, "automobiliste/reserve.html", _reserve_ctx(place, vehicle, hours, starts_at, "La plaque est obligatoire."))
        try:
            reservation = services.create_reservation(request.user, place, starts_at, hours, plate)
            return redirect("auto:payment", pk=reservation.pk)
        except ValueError as exc:
            return render(request, "automobiliste/reserve.html", _reserve_ctx(place, vehicle, hours, starts_at, str(exc)))
    return render(request, "automobiliste/reserve.html", _reserve_ctx(place, vehicle, hours, starts_at))


@auto_only
def quote_view(request, place_id):
    place = get_object_or_404(Place, pk=place_id)
    try:
        hours = int(request.GET.get("hours", 2))
    except (TypeError, ValueError):
        hours = 2
    ctx = _reserve_ctx(place, None, hours, _parse_start(request))
    return render(request, "automobiliste/_quote.html", ctx)


@auto_only
def payment(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, user=request.user, status=Reservation.Status.EN_ATTENTE)
    methods = [
        ("orange", "Orange Money", "OM", "background:#FF7900;color:#fff", "Paiement via votre compte Orange"),
        ("mtn", "MTN MoMo", "MTN", "background:#FFCC00;color:#111", "Paiement via votre compte MTN"),
    ]
    if request.method == "POST":
        try:
            services.pay(reservation, request.POST.get("method", "orange"), request.POST.get("phone", ""))
            return redirect("auto:pass", pk=reservation.pk)
        except ValueError as exc:
            return render(request, "automobiliste/payment.html", {
                "res": reservation, "methods": methods, "phone": request.POST.get("phone", ""), "error": str(exc),
            })
    return render(request, "automobiliste/payment.html", {"res": reservation, "methods": methods, "phone": request.user.phone})


@auto_only
def pass_view(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, user=request.user)
    total_min = reservation.hours * 60
    left = reservation.minutes_left
    payment = reservation.payments.filter(status=Payment.Status.PAYE).order_by("created_at").first()
    return render(request, "automobiliste/pass.html", {
        "res": reservation, "qr": qr_data_uri(reservation.qr_payload),
        "left_h": left // 60, "left_m": left % 60,
        "pct": max(0, min(100, round(100 * left / total_min))) if total_min else 0,
        "payment": payment,
    })


@require_POST
@auto_only
def extend_view(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, user=request.user, status=Reservation.Status.ACTIVE)
    try:
        services.extend(reservation, 1, method=Payment.Method.CASH)
    except ValueError as exc:
        return render(request, "automobiliste/pass.html", {"res": reservation, "error": str(exc)})
    return redirect("auto:pass", pk=pk)


@require_POST
@auto_only
def cancel_view(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, user=request.user)
    try:
        services.cancel(reservation)
    except ValueError:
        pass
    return redirect("auto:reservations")


@auto_only
def my_reservations(request):
    tab = request.GET.get("tab", "encours")
    queryset = request.user.reservations.select_related("place__zone__site")
    items = queryset.filter(status=Reservation.Status.ACTIVE) if tab == "encours" else queryset.exclude(
        status__in=(Reservation.Status.ACTIVE, Reservation.Status.EN_ATTENTE)
    )[:20]
    return render(request, "automobiliste/reservations.html", {"items": items, "tab": tab})


@auto_only
def notifications(request):
    events = []
    for reservation in request.user.reservations.select_related("place__zone__site").order_by("-updated_at")[:8]:
        if reservation.status == Reservation.Status.ACTIVE and 0 < reservation.minutes_left <= 30:
            events.append({"icon": "clock", "tint": "tint-o", "title": f"Votre stationnement se termine dans {reservation.minutes_left} min", "sub": f"Place {reservation.place.code} · {reservation.place.zone.site}", "when": reservation.ends_at, "unread": True})
        if reservation.status == Reservation.Status.ACTIVE:
            events.append({"icon": "credit-card", "tint": "tint-g", "title": "Paiement confirmé", "sub": f"{reservation.total} FCFA", "when": reservation.updated_at, "unread": False})
        elif reservation.status == Reservation.Status.TERMINEE:
            events.append({"icon": "check", "tint": "", "title": "Réservation terminée", "sub": f"Place {reservation.place.code} · {reservation.place.zone.site}", "when": reservation.ends_at, "unread": False})
    return render(request, "automobiliste/notifications.html", {"events": events})


@auto_only
def profile(request):
    if request.method == "POST" and request.POST.get("plate"):
        Vehicle.objects.create(owner=request.user, plate=request.POST["plate"].strip().upper(), model=request.POST.get("model", ""))
        return redirect("auto:profile")
    return render(request, "automobiliste/profile.html", {"vehicles": request.user.vehicles.all()})
