from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("issues", views.IssueViewSet, basename="issue")

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/me/", views.MeView.as_view()),
    path("hotspots/", views.HotspotView.as_view()),
    path("analytics/", views.AnalyticsView.as_view()),
    path("", include(router.urls)),
]
