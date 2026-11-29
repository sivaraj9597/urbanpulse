import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand
from django.utils import timezone

from issues.models import Issue, StatusUpdate

User = get_user_model()
# Neighbourhood centres in Chennai; issues cluster around them so hotspots appear.
AREAS = [("T. Nagar", 13.0418, 80.2341, 14), ("Anna Nagar", 13.0850, 80.2101, 9),
         ("Velachery", 12.9815, 80.2180, 12), ("Adyar", 13.0012, 80.2565, 7),
         ("Tambaram", 12.9249, 80.1000, 6), ("Guindy", 13.0067, 80.2206, 8)]
TEXT = {
    "pothole": [("Deep pothole on main road", "Large pothole damaging two-wheelers, worse after rain."),
                ("Road surface caved in", "Asphalt has collapsed near the bus stop; vehicles swerve into traffic.")],
    "garbage": [("Garbage pile not collected", "Waste has been piling up for days and is spilling onto the road."),
                ("Overflowing community bin", "Bin overflows daily and the smell is affecting nearby shops.")],
    "streetlight": [("Streetlight not working", "Whole stretch is dark at night, unsafe for pedestrians."),
                    ("Damaged streetlight pole", "Pole is leaning with exposed wiring near the footpath.")],
}


class Command(BaseCommand):
    help = "Load demo users and ~60 geo-clustered civic issues (use --reset to wipe issues first)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true")

    def handle(self, *args, **opts):
        if opts["reset"]:
            Issue.objects.all().delete()
        if Issue.objects.exists():
            return self.stdout.write("Issues already exist; use --reset to reload.")
        rnd = random.Random(42)
        admin, _ = User.objects.get_or_create(username="admin", defaults={"email": "admin@urbanpulse.test", "is_staff": True, "is_superuser": True})
        admin.set_password("admin12345"); admin.save()
        citizens = []
        for name in ("asha", "ravi", "meera", "karthik"):
            u, _ = User.objects.get_or_create(username=name, defaults={"email": f"{name}@urbanpulse.test"})
            u.set_password("citizen12345"); u.save(); citizens.append(u)

        for area, lat, lng, n in AREAS:
            for _ in range(n):
                cat = rnd.choice(list(TEXT))
                title, desc = rnd.choice(TEXT[cat])
                issue = Issue.objects.create(
                    reporter=rnd.choice(citizens), category=cat, title=f"{title} ({area})", description=desc,
                    address=f"{area}, Chennai",
                    location=Point(lng + rnd.gauss(0, 0.0018), lat + rnd.gauss(0, 0.0018), srid=4326))
                created = timezone.now() - timedelta(days=rnd.randint(0, 28), hours=rnd.randint(0, 20))
                status = rnd.choices(Issue.Status.values, weights=[45, 25, 25, 5])[0]
                Issue.objects.filter(pk=issue.pk).update(created_at=created)
                StatusUpdate.objects.filter(issue=issue).delete()
                StatusUpdate.objects.create(issue=issue, status="reported", note="Report received.")
                if status != "reported":
                    when = created + timedelta(hours=rnd.randint(6, 90))
                    Issue.objects.filter(pk=issue.pk).update(
                        status=status, resolved_at=when if status == "resolved" else None)
                    StatusUpdate.objects.create(issue=issue, status=status, author=admin,
                                                note={"in_progress": "Crew assigned.", "resolved": "Fixed and verified.",
                                                      "rejected": "Could not verify the problem on site."}[status])
                if rnd.random() < 0.5:
                    issue.upvotes.add(*rnd.sample(citizens, rnd.randint(1, 3)))
        self.stdout.write(self.style.SUCCESS(
            f"Seeded {Issue.objects.count()} issues. Admin: admin / admin12345. Citizen: asha / citizen12345."))
