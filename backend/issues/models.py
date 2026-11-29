from django.conf import settings
from django.contrib.gis.db import models


class Issue(models.Model):
    class Category(models.TextChoices):
        POTHOLE = "pothole", "Pothole"
        GARBAGE = "garbage", "Garbage"
        STREETLIGHT = "streetlight", "Damaged streetlight"

    class Status(models.TextChoices):
        REPORTED = "reported", "Reported"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"
        REJECTED = "rejected", "Rejected"

    ACTIVE = (Status.REPORTED, Status.IN_PROGRESS)

    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="issues")
    category = models.CharField(max_length=20, choices=Category.choices)
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=2000)
    address = models.CharField(max_length=255, blank=True)
    # geography=True -> distances are measured in metres on the spheroid
    location = models.PointField(geography=True, srid=4326)
    photo = models.ImageField(upload_to="issues/%Y/%m/", blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REPORTED)
    upvotes = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="supported_issues", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["category", "status"], name="issue_category_status_idx")]

    def __str__(self):
        return f"#{self.pk} {self.get_category_display()}: {self.title}"


class StatusUpdate(models.Model):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="updates")
    status = models.CharField(max_length=20, choices=Issue.Status.choices)
    note = models.CharField(max_length=500, blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
