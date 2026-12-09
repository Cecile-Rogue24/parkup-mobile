from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.access.models import Incident, Passage
from apps.access.services import inspect_access, process_access
from apps.accounts.models import User
from apps.alerts.models import Alert
from apps.parkings.models import Place, Site, Zone
from apps.pricing.models import Tarif
from apps.reservations.models import Payment, Reservation
from apps.reservations.services import create_reservation, extend, pay


class FullParkingFlowTests(TestCase):
    def setUp(self):
        self.site = Site.objects.create(name="Flow Site", quarter="Akwa")
        Tarif.objects.create(site=self.site)
        self.zone = Zone.objects.create(site=self.site, name="A")
        self.place = Place.objects.create(zone=self.zone, code="A-01")
        self.client_user = User.objects.create_user("flow-client", password="x", role="automobiliste")
        self.agent = User.objects.create_user("flow-agent", password="x", role="agent")

    def test_booking_entry_extension_and_paid_exit_release_place(self):
        start = timezone.now()
        reservation = create_reservation(self.client_user, self.place, start, 2, "LT 123 AB")
        pay(reservation, Payment.Method.CASH, "")
        entry = process_access(reservation.code, self.agent, checked_at=start + timedelta(minutes=5))
        self.assertTrue(entry["opened"])
        self.place.refresh_from_db()
        self.assertEqual(self.place.status, Place.Status.OCCUPEE)
        extended = extend(reservation, 1)
        self.assertEqual(extended.total, 1500)
        self.assertEqual(list(extended.payments.order_by("pk").values_list("amount", flat=True)), [1000, 500])

        checkout_at = start + timedelta(hours=3, minutes=11)
        decision = inspect_access(reservation.plate, checkout_at)
        self.assertTrue(decision["is_exit"])
        self.assertEqual(decision["penalty"], 1000)
        self.assertFalse(process_access(reservation.plate, self.agent, checked_at=checkout_at)["opened"])
        result = process_access(reservation.plate, self.agent, accept_payment=True, checked_at=checkout_at)
        self.assertTrue(result["opened"])
        reservation.refresh_from_db()
        self.place.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.TERMINEE)
        self.assertEqual(self.place.status, Place.Status.LIBRE)
        self.assertEqual(list(reservation.payments.order_by("pk").values_list("amount", flat=True)), [1000, 500, 1000])

    def test_refused_unknown_access_creates_passage_incident_and_alert(self):
        result = process_access("UNKNOWN", self.agent)
        self.assertFalse(result["opened"])
        self.assertTrue(Passage.objects.filter(result=Passage.Result.KO).exists())
        self.assertEqual(Incident.objects.count(), 1)
        self.assertEqual(Alert.objects.count(), 1)

    def test_no_show_expires_and_releases_reserved_place(self):
        start = timezone.now() - timedelta(hours=1)
        reservation = create_reservation(self.client_user, self.place, start, 2, "LT 123 AB")
        pay(reservation, Payment.Method.CASH, "")
        self.assertEqual(Reservation.objects.get(pk=reservation.pk).status, Reservation.Status.ACTIVE)
        from apps.reservations.services import expire_no_shows
        self.assertEqual(expire_no_shows(now=timezone.now()), 1)
        reservation.refresh_from_db()
        self.place.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.EXPIREE)
        self.assertEqual(self.place.status, Place.Status.LIBRE)
