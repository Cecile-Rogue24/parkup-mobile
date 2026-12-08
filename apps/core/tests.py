from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.parkings.models import Place, Site, Zone
from apps.pricing.models import Tarif
from apps.reservations import services
from apps.reservations.models import Reservation


class ParkupBase(TestCase):
    def setUp(self):
        self.site = Site.objects.create(name="Akwa Centre", quarter="Akwa")
        Tarif.objects.create(site=self.site)
        self.zone = Zone.objects.create(site=self.site, name="Sous-sol A")
        self.place = Place.objects.create(zone=self.zone, code="A-01")
        self.driver = User.objects.create_user("aicha", password="x", role="automobiliste", first_name="Aïcha", last_name="Nkoulou")
        self.agent = User.objects.create_user("marcel", password="x", role="agent")
        self.boss = User.objects.create_user("olympe", password="x", role="exploitant")

class TarifTests(ParkupBase):
    def test_total_hourly_and_day_pass(self):
        tarif = self.site.tarif
        self.assertEqual(tarif.total("standard", 2), 1000)
        self.assertEqual(tarif.total("standard", 24), tarif.day_pass)

class RoleTests(ParkupBase):
    def test_home_redirects_by_role(self):
        for user, target in [(self.driver, "auto:plan"), (self.agent, "agent:dashboard"), (self.boss, "exploitant:dashboard")]:
            self.client.force_login(user)
            self.assertRedirects(self.client.get(reverse("core:home")), reverse(target), fetch_redirect_response=False)

    def test_roles_are_isolated(self):
        self.client.force_login(self.driver)
        self.assertEqual(self.client.get(reverse("agent:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("exploitant:dashboard")).status_code, 403)

    def test_anonymous_goes_to_login(self):
        self.assertEqual(self.client.get(reverse("auto:plan")).status_code, 302)
        
    def test_exploitant_is_super_admin(self):
        self.assertTrue(self.boss.is_staff and self.boss.is_superuser)
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_createsuperuser_becomes_exploitant(self):
        su = User.objects.create_superuser("root", "r@x.cm", "x")
        self.assertEqual(su.role, "exploitant")


class ReservationFlowTests(ParkupBase):
    def test_reserve_pay_and_pass(self):
        self.client.force_login(self.driver)
        r = self.client.post(reverse("auto:reserve", args=[self.place.pk]), {"date": "2030-01-01", "time": "15:00", "hours": "2", "plate": "lt 214 ab"})
        res = Reservation.objects.get()
        self.assertRedirects(r, reverse("auto:payment", args=[res.pk]), fetch_redirect_response=False)
        self.assertEqual((res.plate, res.total), ("LT 214 AB", 1000))
        self.client.post(reverse("auto:payment", args=[res.pk]), {"method": "orange", "phone": "677123456"})
        res.refresh_from_db()
        self.place.refresh_from_db()
        self.assertEqual((res.status, self.place.status), ("active", "reservee"))
        page = self.client.get(reverse("auto:pass", args=[res.pk]))
        self.assertContains(page, "data:image/png;base64")

    def test_cannot_book_taken_place(self):
        Place.objects.filter(pk=self.place.pk).update(status="occupee")
        with self.assertRaises(ValueError):
            services.create_reservation(self.driver, self.place, timezone.now(), 1, "LT 1 AA")

class AccessControlTests(ParkupBase):
    def _active(self, start_offset_min):
        return Reservation.objects.create(user=self.driver, place=self.place, plate="LT 214 AB", starts_at=timezone.now() + timedelta(minutes=start_offset_min),
                                          hours=2, total=1000, status="active")

    def test_valid_ticket_opens_gate(self):
        res = self._active(-10)
        self.client.force_login(self.agent)
        self.assertContains(self.client.get(reverse("agent:lookup"), {"q": res.code}), "Accès autorisé")
        self.assertContains(self.client.post(reverse("agent:open"), {"q": res.code}), "Barrière ouverte")

    def test_expired_ticket_is_refused_with_penalty(self):
        res = self._active(-300)
        self.client.force_login(self.agent)
        page = self.client.get(reverse("agent:lookup"), {"q": res.plate})
        self.assertContains(page, "Ticket invalide")
        self.assertContains(page, "Encaisser")

    def test_unknown_code_is_refused(self):
        self.client.force_login(self.agent)
        self.assertContains(self.client.get(reverse("agent:lookup"), {"q": "NOPE"}), "Ticket invalide")
    
    