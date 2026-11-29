from collections import Counter, defaultdict
from datetime import timedelta

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from django.utils import timezone
from rest_framework import generics, mixins, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Issue, StatusUpdate
from .serializers import IssueSerializer, RegisterSerializer, UserSerializer

DUPLICATE_RADIUS_M = 50   # same category, still open, within this distance => likely duplicate
HOTSPOT_GRID_DEG = 0.005  # ~550 m grid cells for hotspot clustering


def find_duplicates(category, point, radius_m=DUPLICATE_RADIUS_M):
    return (Issue.objects.filter(category=category, status__in=Issue.ACTIVE,
                                 location__distance_lte=(point, D(m=radius_m)))
            .select_related("reporter").prefetch_related("upvotes", "updates__author")
            .annotate(distance=Distance("location", point)).order_by("distance")[:5])


def compute_hotspots(limit=12):
    cells = defaultdict(list)
    for i in Issue.objects.filter(status__in=Issue.ACTIVE).only("category", "location"):
        cells[(round(i.location.y / HOTSPOT_GRID_DEG), round(i.location.x / HOTSPOT_GRID_DEG))].append(i)
    out = []
    for items in cells.values():
        if len(items) < 2:
            continue
        out.append({
            "lat": sum(i.location.y for i in items) / len(items),
            "lng": sum(i.location.x for i in items) / len(items),
            "count": len(items),
            "top_category": Counter(i.category for i in items).most_common(1)[0][0],
        })
    return sorted(out, key=lambda h: -h["count"])[:limit]


class IssueViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                   viewsets.GenericViewSet):
    serializer_class = IssueSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action == "set_status":
            return [IsAdminUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = Issue.objects.select_related("reporter").prefetch_related("upvotes", "updates__author")
        p = self.request.query_params
        if p.get("category") in Issue.Category.values:
            qs = qs.filter(category=p["category"])
        if p.get("status") in Issue.Status.values:
            qs = qs.filter(status=p["status"])
        if p.get("mine"):
            qs = qs.filter(reporter=self.request.user) if self.request.user.is_authenticated else qs.none()
        return qs

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        force = str(request.data.get("force", "")).lower() in ("1", "true", "yes")
        if not force:
            dupes = find_duplicates(d["category"], Point(d["longitude"], d["latitude"], srid=4326))
            if dupes:
                return Response({
                    "detail": f"A similar open report already exists within {DUPLICATE_RADIUS_M} m.",
                    "duplicates": IssueSerializer(dupes, many=True, context=self.get_serializer_context()).data,
                }, status=409)
        issue = ser.save(reporter=request.user)
        StatusUpdate.objects.create(issue=issue, status=Issue.Status.REPORTED, note="Report received.")
        return Response(self.get_serializer(self.get_queryset().get(pk=issue.pk)).data, status=201)

    @action(detail=True, methods=["post"])
    def upvote(self, request, pk=None):
        issue = self.get_object()
        issue.upvotes.add(request.user)
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request, pk=None):
        issue = self.get_object()
        new = request.data.get("status")
        if new not in Issue.Status.values:
            return Response({"status": [f"Choose one of: {', '.join(Issue.Status.values)}."]}, status=400)
        issue.status = new
        issue.resolved_at = timezone.now() if new == Issue.Status.RESOLVED else None
        issue.save(update_fields=["status", "resolved_at", "updated_at"])
        StatusUpdate.objects.create(issue=issue, status=new, author=request.user,
                                    note=(request.data.get("note") or "").strip()[:500])
        return Response(self.get_serializer(self.get_object()).data)


class HotspotView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(compute_hotspots())


class AnalyticsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        qs = Issue.objects.all()
        start = timezone.localdate() - timedelta(days=29)
        daily = {r["d"]: r["n"] for r in
                 qs.filter(created_at__date__gte=start).values(d=F("created_at__date")).annotate(n=Count("id"))}
        series = [{"date": (start + timedelta(days=i)).isoformat(),
                   "count": daily.get(start + timedelta(days=i), 0)} for i in range(30)]
        avg = qs.filter(resolved_at__isnull=False).aggregate(
            a=Avg(ExpressionWrapper(F("resolved_at") - F("created_at"), output_field=DurationField())))["a"]
        return Response({
            "total": qs.count(),
            "by_status": {r["status"]: r["n"] for r in qs.values("status").annotate(n=Count("id"))},
            "by_category": {r["category"]: r["n"] for r in qs.values("category").annotate(n=Count("id"))},
            "daily": series,
            "avg_resolution_hours": round(avg.total_seconds() / 3600, 1) if avg else None,
            "hotspots": compute_hotspots(),
        })


class RegisterView(generics.CreateAPIView):
    # No authentication: a stale/invalid token header must not turn sign-up into a 401.
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data}, status=201)


class LoginView(ObtainAuthToken):
    # No authentication: a stale/invalid token header must not turn login into a 401.
    authentication_classes = []

    def post(self, request, *args, **kwargs):
        ser = self.serializer_class(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        user = ser.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data})


class MeView(generics.RetrieveAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user
