"""Jeu de données de démonstration aligné sur les maquettes : python manage.py seed_demo"""
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.access.models import Incident, Passage
from apps.accounts.models import User
from apps.alerts.models import Alert
from apps.parkings.models import Place, Site, Zone
from apps.pricing.models import Tarif
from apps.reservations.models import Payment, Reservation, Vehicle

PASSWORD = "parkup2026"
HOUR_WEIGHTS = [36, 48, 32, 70, 56, 84, 60, 72, 44, 80, 90, 104]  # 07h..18h

class Command(BaseCommand):
    help = "Crée des données de démonstration (sites, places, utilisateurs, réservations…)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Supprime les données métier avant de recréer.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            for m in (Passage, Incident, Alert, Payment, Reservation, Vehicle, Place, Zone, Tarif, Site):
                m.objects.all().delete()
            User.objects.exclude(is_superuser=True).delete()
        if Site.objects.exists():
            self.stdout.write("Données déjà présentes (utilisez --reset pour repartir de zéro).")
            return
        rnd = random.Random(7)
        users = self.users()
        sites = self.sites(rnd)
        self.activity(rnd, users, sites)
        self.stdout.write(self.style.SUCCESS("Démo prête. Comptes : aicha.nkoulou@mail.cm (automobiliste), marcel (agent), olympe (exploitant), admin — mot de passe : %s" % PASSWORD))

    def users(self):
        def mk(username, first, last, role, phone="", **extra):
            u = User.objects.create_user(username=username, email=username if "@" in username else "", password=PASSWORD,
                                         first_name=first, last_name=last, role=role, phone=phone, **extra)
            return u
        if not User.objects.filter(is_superuser=True).exists():
                User.objects.create_superuser("admin", "admin@parkup.cm", PASSWORD)
        mk("marcel", "Marcel", "Njoya", User.Role.AGENT, "677000001")
        mk("olympe", "Olympe", "L.", User.Role.EXPLOITANT, "677000002")
        clients = [("aicha.nkoulou@mail.cm", "Aïcha", "Nkoulou", "LT 214 AB", "Toyota Corolla"), ("jp.mbarga@mail.cm", "Jean-Paul", "Mbarga", "LT 508 CD", "Honda Civic"),
                   ("estelle.t@mail.cm", "Estelle", "Tchouaméni", "LT 977 EF", "Kia Rio"), ("brice.fotso@mail.cm", "Brice", "Fotso", "LT 331 GH", "Hyundai i10"),
                   ("carine.ngo@mail.cm", "Carine", "Ngo Bayiha", "LT 640 JK", "Nissan Sunny"), ("serge.kamga@mail.cm", "Serge", "Kamga", "LT 152 LM", "Toyota Yaris")]
        out = []
        for email, first, last, plate, model in clients:
            u = mk(email, first, last, User.Role.AUTOMOBILISTE, "6 77 12 34 56")
            Vehicle.objects.create(owner=u, plate=plate, model=model, is_primary=True)
            out.append(u)
        Vehicle.objects.create(owner=out[0], plate="LT 733 DK", model="Suzuki Alto")
        return out

    def sites(self, rnd):
        spec = {
            "Akwa Centre": ("Akwa", True, [("Sous-sol A", "A", 120), ("Niveau 1", "B", 80), ("Extérieur VIP", "VIP", 40)]),
            "Bonapriso": ("Bonapriso", True, [("Extérieur VIP", "VIP", 60), ("Niveau 1", "B", 36)]),
            "Bonamoussadi": ("Bonamoussadi", True, [("Niveau 1", "B", 90), ("Niveau 2", "N2", 60)]),
            "Makepe": ("Makepe", False, [("Niveau 2", "N2", 80)]),
        }
        pattern = "LLORLOLLRLLOLRLLOOLL"  # 20 premières places du Sous-sol A (comme la maquette)
        code_map = {"L": Place.Status.LIBRE, "R": Place.Status.RESERVEE, "O": Place.Status.OCCUPEE}
        made = []
        for name, (quarter, active, zones) in spec.items():
            site = Site.objects.create(name=name, quarter=quarter, is_active=active)
            Tarif.objects.create(site=site)
            places = []
            for pos, (zname, prefix, count) in enumerate(zones):
                zone = Zone.objects.create(site=site, name=zname, position=pos)
                for i in range(1, count + 1):
                    kind = Place.Kind.VIP if prefix == "VIP" else Place.Kind.STANDARD
                    if prefix != "VIP" and i % 15 == 3:
                        kind = Place.Kind.PMR
                    elif prefix != "VIP" and i % 10 == 5:
                        kind = Place.Kind.BORNE
                    places.append(Place(zone=zone, code=f"{prefix}-{i:02d}", kind=kind))
            total = len(places)
            if name == "Akwa Centre":
                statuses = [code_map[c] for c in pattern]
                rest = [Place.Status.LIBRE] * 41 + [Place.Status.RESERVEE] * 19 + [Place.Status.OCCUPEE] * 160
                rnd.shuffle(rest)
                statuses += rest
            elif not active:
                statuses = [Place.Status.LIBRE] * total
            else:
                statuses = [rnd.choices(list(code_map.values()), weights=[25, 10, 65])[0] for _ in range(total)]
            for p, s in zip(places, statuses):
                p.status = s
            Place.objects.bulk_create(places)
            made.append(site)
        return made

    def activity(self, rnd, users, sites):
        now = timezone.localtime()
        akwa = Place.objects.filter(zone__site=sites[0])
        reserved = list(akwa.filter(status=Place.Status.RESERVEE))
        aicha = users[0]
        # réservation active d'Aïcha (affichée dans le pass QR)
        p = reserved[0]
        r = Reservation.objects.create(user=aicha, place=p, plate="LT 214 AB", starts_at=now - timedelta(minutes=40), hours=2,
                                       total=p.zone.site.tarif.total(p.kind, 2), status=Reservation.Status.ACTIVE)
        Payment.objects.create(reservation=r, method=Payment.Method.ORANGE, phone="677123456", amount=r.total, status=Payment.Status.PAYE)
        for d, plate, h in [(7, "LT 214 AB", 3), (13, "LT 214 AB", 2), (20, "LT 733 DK", 1)]:
            p = rnd.choice(list(akwa[:60]))
            rr = Reservation.objects.create(user=aicha, place=p, plate=plate, starts_at=now - timedelta(days=d), hours=h,
                                            total=p.zone.site.tarif.total(p.kind, h), status=Reservation.Status.TERMINEE)
            Payment.objects.create(reservation=rr, method=Payment.Method.MTN, amount=rr.total, status=Payment.Status.PAYE)
        # activité du jour : ~480 réservations payées, dont 112 actives
        places = list(akwa)
        clients = users[1:]
        res, pays = [], []
        for i in range(480):
            p = rnd.choice(places)
            h = rnd.choice([1, 2, 2, 3, 4])
            u = rnd.choice(clients)
            v = u.vehicles.first()
            st = Reservation.Status.ACTIVE if i < 112 else rnd.choice([Reservation.Status.TERMINEE, Reservation.Status.TERMINEE, Reservation.Status.EXPIREE, Reservation.Status.ANNULEE])
            res.append(Reservation(user=u, place=p, plate=v.plate, starts_at=now - timedelta(minutes=rnd.randint(5, 600)), hours=h,
                                   total=p.zone.site.tarif.total(p.kind, h), status=st))
        Reservation.objects.bulk_create(res)
        for r in Reservation.objects.filter(pk__gt=aicha.reservations.first().pk).order_by("pk")[:480]:
            if r.status != Reservation.Status.ANNULEE:
                pays.append(Payment(reservation=r, method=rnd.choice([Payment.Method.ORANGE, Payment.Method.MTN]), amount=r.total * 2, status=Payment.Status.PAYE))
        Payment.objects.bulk_create(pays)
        # passages du jour réparties sur les heures (courbe d'affluence)
        agent = User.objects.get(username="marcel")
        passages = []
        pool = list(Reservation.objects.filter(place__zone__site=sites[0]).select_related("user")[:200])
        for idx, w in enumerate(HOUR_WEIGHTS):
            for _ in range(w):
                ok = rnd.random() > 0.06
                r = rnd.choice(pool)
                passages.append(Passage(plate=r.plate if ok else f"LT {rnd.randint(100, 999)} {rnd.choice(['AB', 'CD', 'EF', 'GH'])}", reservation=r if ok else None, result="ok" if ok else "ko", agent=agent))
        Passage.objects.bulk_create(passages)
        for i, p in enumerate(Passage.objects.order_by("pk")):
            idx = min(i // 1, 10 ** 6)
        hours = []
        for idx, w in enumerate(HOUR_WEIGHTS):
            hours += [7 + idx] * w
        ps = list(Passage.objects.order_by("pk"))
        for p, h in zip(ps, hours):
            p.created_at = now.replace(hour=h, minute=rnd.randint(0, 59), second=0, microsecond=0)
        Passage.objects.bulk_update(ps, ["created_at"])
        # alertes et incidents
        site = sites[0]
        for kind, msg, loc in [("depassement", "LT 640 JK dépasse sa durée de 35 min", "Akwa · Place A-31"), ("bloquee", "Place VIP-02 occupée sans réservation", "Akwa · Extérieur VIP"),
                               ("technique", "Borne EV-05 hors ligne depuis 13 h 50", "Akwa · Sous-sol A"), ("depassement", "LT 508 CD dépasse de 10 min", "Akwa · Place VIP-03"),
                               ("technique", "Barrière Nord : capteur à vérifier", "Akwa · Entrée Nord")]:
            Alert.objects.create(site=site, kind=kind, message=msg, location=loc)
        for kind, loc, st in [("occupee", "VIP-02 · Extérieur VIP", "ouvert"), ("borne", "EV-05 · Sous-sol A", "en_cours"), ("barriere", "Entrée Nord", "resolu")]:
            Incident.objects.create(kind=kind, location=loc, status=st, reported_by=agent)
