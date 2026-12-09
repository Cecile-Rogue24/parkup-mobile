from django.test import TestCase

from apps.access.models import Passage
from apps.access.services import inspect_access, process_access
from apps.accounts.models import User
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
        reservation = create_reservation(self.client_user, self.place, timezone.now(), 2, "LT 123 AB")
        pay(reservation, Payment.Method.CASH, "")
        entry = process_access(reservation.code, self.agent)
        self.assertTrue(entry["opened"])
        self.place.refresh_from_db()
        self.assertEqual(self.place.status, Place.Status.OCCUPEE)
        extended = extend(reservation, 1)
        self.assertEqual(extended.total, 1500)
        checkout_at = timezone.now() + __import__("datetime").timedelta(hours=3)
        decision = inspect_access(reservation.plate, checkout_at)
        self.assertTrue(decision["is_exit"])
        result = process_access(reservation.plate, self.agent, accept_payment=True, checked_at=checkout_at)
        self.assertTrue(result["opened"])
        reservation.refresh_from_db()
        self.place.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.TERMINEE)
        self.assertEqual(self.place.status, Place.Status.LIBRE)

    def test_refused_unknown_access_creates_passage_incident_and_alert(self):
        result = process_access("UNKNOWN", self.agent)
        self.assertFalse(result["opened"])
        self.assertTrue(Passage.objects.filter(result=Passage.Result.KO).exists())
        from apps.access.models import Incident
        from apps.alerts.models import Alert
        self.assertEqual(Incident.objects.count(), 1)
        self.assertEqual(Alert.objects.count(), 1)
