# Initial schema for UrbanPulse civic reports.
import django.contrib.gis.db.models.fields
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Issue",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("category", models.CharField(choices=[("pothole", "Pothole"), ("garbage", "Garbage"), ("streetlight", "Damaged streetlight")], max_length=20)),
                ("title", models.CharField(max_length=120)),
                ("description", models.TextField(max_length=2000)),
                ("address", models.CharField(blank=True, max_length=255)),
                ("location", django.contrib.gis.db.models.fields.PointField(srid=4326, geography=True)),
                ("photo", models.ImageField(blank=True, null=True, upload_to="issues/%Y/%m/")),
                ("status", models.CharField(choices=[("reported", "Reported"), ("in_progress", "In progress"), ("resolved", "Resolved"), ("rejected", "Rejected")], default="reported", max_length=20)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("reporter", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="issues", to=settings.AUTH_USER_MODEL)),
                ("upvotes", models.ManyToManyField(blank=True, related_name="supported_issues", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(
            model_name="issue",
            index=models.Index(fields=["category", "status"], name="issue_category_status_idx"),
        ),
        migrations.CreateModel(
            name="StatusUpdate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("reported", "Reported"), ("in_progress", "In progress"), ("resolved", "Resolved"), ("rejected", "Rejected")], max_length=20)),
                ("note", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("author", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ("issue", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="updates", to="issues.issue")),
            ],
            options={"ordering": ["created_at", "id"]},
        ),
    ]
