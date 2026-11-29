from django.contrib.gis import admin

from .models import Issue, StatusUpdate


@admin.register(Issue)
class IssueAdmin(admin.GISModelAdmin):
    list_display = ("id", "title", "category", "status", "reporter", "created_at")
    list_filter = ("category", "status")
    search_fields = ("title", "description", "address")


admin.site.register(StatusUpdate)
