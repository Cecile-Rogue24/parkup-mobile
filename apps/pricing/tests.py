from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.test import TestCase

from apps.accounts.models import User
from apps.parkings.models import Place, Site, Zone
from apps.pricing.models import Tarif
from apps.pricing.services import calculate_charge, exit_balance, overstay_amount, snapshot_for_place
from apps.reservations import services as reservation_services
from apps.reservations.models import Payment, Reservation

DOUALA = ZoneInfo("Africa/Douala")


class PricingEngineTests(TestCase):
    def setUp(self):
        self.site = Site.objects.create(name="Test Site", quarter="Akwa")
        self.tarif = Tarif.objects.create(site=self.site, price_standard=500, price_pmr=400, price_vip=1000, day_pass=3000,
                                          penalty_per_hour=1000, grace_minutes=10, free_grace_minutes=15)
        self.zone = Zone.objects.create(site=self.site, name="Sous-sol")
        self.place = Place.objects.create(zone=self.zone, code="A-01")
        self.user = User.objects.create_user("pricing-user", password="x", role="automobiliste")
        self.start = datetime(2026, 12, 8, 10, 0, tzinfo=DOUALA)

    def test_rounds_up_partial_hour(self):
        breakdown = calculate_charge("standard", self.start, 61, snapshot_for_place(self.place))
        self.assertEqual(breakdown["total"], 1000)
        self.assertEqual(breakdown["daily_charges"][0]["billable_hours"], 2)

    def test_rounding_is_based_on_elapsed_hours_not_clock_hour_boundaries(self):
        start = self.start + timedelta(minutes=30)
        breakdown = calculate_charge("standard", start, 3 * 60, snapshot_for_place(self.place))
        self.assertEqual(breakdown["total"], 1500)
        self.assertEqual(breakdown["daily_charges"][0]["billable_hours"], 3)

    def test_daily_cap_after_hour_rounding(self):
        breakdown = calculate_charge("standard", self.start, 7 * 60, snapshot_for_place(self.place))
        self.assertEqual(breakdown["daily_charges"][0]["raw_amount"], 3500)
        self.assertEqual(breakdown["total"], 3000)

    def test_midnight_is_split_by_douala_calendar_day(self):
        start = datetime(2026, 12, 8, 23, 30, tzinfo=DOUALA)
        breakdown = calculate_charge("standard", start, 60, snapshot_for_place(self.place))
        self.assertEqual([line["date"] for line in breakdown["daily_charges"]], ["2026-12-08", "2026-12-09"])
        self.assertEqual(breakdown["total"], 1000)

    def test_walk_in_grace_is_free_only_through_15_minutes(self):
        snap = snapshot_for_place(self.place)
        self.assertEqual(calculate_charge("standard", self.start, 15, snap, free_grace=True)["total"], 0)
        result = calculate_charge("standard", self.start, 16, snap, free_grace=True)
        self.assertEqual(result["total"], 500)
        self.assertEqual(result["free_grace_minutes_applied"], 15)
        self.assertEqual(calculate_charge("standard", self.start, 15, snap, free_grace=False)["total"], 500)

    def test_uses_selected_place_kind(self):
        self.assertEqual(calculate_charge("pmr", self.start, 60, snapshot_for_place(self._place("pmr")))["total"], 400)
        self.assertEqual(calculate_charge("vip", self.start, 60, snapshot_for_place(self._place("vip")))["total"], 1000)

    def _place(self, kind):
        return Place.objects.create(zone=self.zone, code=f"{kind}-01", kind=kind)

    def test_overstay_applies_tolerance_then_started_hour(self):
        snap = snapshot_for_place(self.place)
        end = self.start + timedelta(hours=2)
        self.assertEqual(overstay_amount(end, end + timedelta(minutes=10), snap)["amount"], 0)
        self.assertEqual(overstay_amount(end, end + timedelta(minutes=11), snap)["amount"], 1000)
        self.assertEqual(overstay_amount(end, end + timedelta(hours=1, minutes=10), snap)["amount"], 1000)

    def test_snapshot_survives_future_tariff_change(self):
        reservation = reservation_services.create_reservation(self.user, self.place, self.start, 2, "LT 123 AB")
        self.assertEqual(reservation.total, 1000)
        reservation_services.pay(reservation, Payment.Method.CASH, "")
        self.tarif.price_standard = 900
        self.tarif.save()
        extended = reservation_services.extend(reservation, 1)
        self.assertEqual(extended.hourly_rate, 500)
        self.assertEqual(extended.total, 1500)
        payments = list(extended.payments.order_by("pk"))
        self.assertEqual([p.amount for p in payments], [1000, 500])
        self.assertEqual(payments[-1].hourly_rate, 500)
        self.assertEqual(payments[-1].pricing_breakdown["payment_type"], "extension")

    def test_exit_balance_subtracts_every_paid_payment(self):
        reservation = reservation_services.create_reservation(self.user, self.place, self.start, 2, "LT 123 AB")
        reservation.status = Reservation.Status.ACTIVE
        reservation.save(update_fields=["status"])
        Payment.objects.create(reservation=reservation, method="cash", amount=700, status="paye")
        Payment.objects.create(reservation=reservation, method="cash", amount=300, status="paye")
        Payment.objects.create(reservation=reservation, method="cash", amount=999, status="attente")
        result = exit_balance(reservation, reservation.ends_at + timedelta(minutes=11))
        self.assertEqual(result["already_paid"], 1000)
        self.assertEqual(result["balance_due"], 1000)

    def test_settlement_records_only_balance_and_preserves_old_payments(self):
        reservation = reservation_services.create_reservation(self.user, self.place, self.start, 2, "LT 123 AB")
        reservation.status = Reservation.Status.ACTIVE
        reservation.save(update_fields=["status"])
        Payment.objects.create(reservation=reservation, method="cash", amount=1000, status="paye")
        previous = reservation.payments.get().pk
        balance = reservation_services.settle_exit(reservation, reservation.ends_at + timedelta(minutes=11))
        self.assertEqual(balance["balance_due"], 1000)
        self.assertEqual(reservation.payments.count(), 2)
        self.assertEqual(reservation.payments.get(pk=previous).amount, 1000)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.TERMINEE)
