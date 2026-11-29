import shutil
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from .models import Issue

User = get_user_model()
TMP_MEDIA = tempfile.mkdtemp()
LAT, LNG = 13.0418, 80.2341


def png(name="p.png"):
    buf = BytesIO()
    Image.new("RGB", (10, 10), "red").save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class ApiTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user("asha", "asha@x.com", "pass12345")
        self.admin = User.objects.create_user("boss", "boss@x.com", "pass12345", is_staff=True)

    def payload(self, **kw):
        data = {"category": "pothole", "title": "Big pothole here", "description": "Deep hole on the main road.",
                "latitude": LAT, "longitude": LNG}
        data.update(kw)
        return data

    def report(self, **kw):
        self.client.force_authenticate(self.user)
        return self.client.post("/api/issues/", self.payload(**kw), format="multipart")

    # --- auth
    def test_register_and_login(self):
        r = self.client.post("/api/auth/register/", {"username": "ravi", "email": "r@x.com", "password": "Str0ng-pass!"})
        self.assertEqual(r.status_code, 201)
        self.assertIn("token", r.data)
        r = self.client.post("/api/auth/login/", {"username": "ravi", "password": "Str0ng-pass!"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data["user"]["is_staff"])

    def test_register_validation(self):
        bad = self.client.post("/api/auth/register/", {"username": "x", "email": "n@x.com", "password": "short"})
        self.assertEqual(bad.status_code, 400)
        dup = self.client.post("/api/auth/register/", {"username": "new", "email": "ASHA@x.com", "password": "Str0ng-pass!"})
        self.assertEqual(dup.status_code, 400)
        self.assertIn("email", dup.data)

    def test_auth_endpoints_ignore_stale_token_header(self):
        stale = {"HTTP_AUTHORIZATION": "Token 0123456789abcdef0123456789abcdef01234567"}
        r = self.client.post("/api/auth/login/", {"username": "asha", "password": "pass12345"}, **stale)
        self.assertEqual(r.status_code, 200, r.data)
        r = self.client.post("/api/auth/register/",
                             {"username": "meera", "email": "m@x.com", "password": "Str0ng-pass!"}, **stale)
        self.assertEqual(r.status_code, 201, r.data)

    def test_login_wrong_password(self):
        r = self.client.post("/api/auth/login/", {"username": "asha", "password": "nope"})
        self.assertEqual(r.status_code, 400)

    # --- reporting + validation
    def test_create_requires_auth(self):
        r = self.client.post("/api/issues/", self.payload(), format="multipart")
        self.assertEqual(r.status_code, 401)

    def test_create_with_photo(self):
        r = self.report(photo=png())
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["status"], "reported")
        self.assertAlmostEqual(r.data["lat"], LAT, places=4)
        self.assertTrue(r.data["photo"])
        self.assertEqual(len(r.data["updates"]), 1)

    def test_rejects_bad_input(self):
        self.assertEqual(self.report(latitude=123).status_code, 400)
        self.assertEqual(self.report(category="noise").status_code, 400)
        self.assertEqual(self.report(title="hi").status_code, 400)
        fake = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        self.assertEqual(self.report(photo=fake).status_code, 400)

    # --- duplicates
    def test_duplicate_detection(self):
        self.assertEqual(self.report().status_code, 201)
        near = self.report(latitude=LAT + 0.0002)  # ~22 m away
        self.assertEqual(near.status_code, 409)
        self.assertEqual(len(near.data["duplicates"]), 1)
        self.assertEqual(Issue.objects.count(), 1)

    def test_not_duplicate_when_far_or_other_category(self):
        self.report()
        self.assertEqual(self.report(latitude=LAT + 0.002).status_code, 201)       # ~220 m
        self.assertEqual(self.report(category="garbage").status_code, 201)

    def test_force_overrides_duplicate_and_upvote_works(self):
        first = self.report().data
        self.assertEqual(self.report(force="true").status_code, 201)
        self.client.force_authenticate(self.admin)
        r = self.client.post(f"/api/issues/{first['id']}/upvote/")
        self.assertEqual(r.data["support_count"], 1)
        self.assertTrue(r.data["supported"])

    # --- status + permissions
    def test_status_admin_only_and_resolution_time(self):
        pk = self.report().data["id"]
        self.assertEqual(self.client.post(f"/api/issues/{pk}/status/", {"status": "resolved"}).status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(f"/api/issues/{pk}/status/", {"status": "bogus"}).status_code, 400)
        r = self.client.post(f"/api/issues/{pk}/status/", {"status": "resolved", "note": "Patched."})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], "resolved")
        self.assertIsNotNone(r.data["resolved_at"])
        self.assertEqual(r.data["updates"][-1]["note"], "Patched.")

    def test_public_list_filters_and_mine(self):
        self.report()
        self.report(category="garbage", latitude=LAT + 0.01)
        self.client.force_authenticate(None)
        self.assertEqual(len(self.client.get("/api/issues/").data), 2)
        self.assertEqual(len(self.client.get("/api/issues/?category=garbage").data), 1)
        self.assertEqual(len(self.client.get("/api/issues/?mine=1").data), 0)
        self.client.force_authenticate(self.user)
        self.assertEqual(len(self.client.get("/api/issues/?mine=1").data), 2)

    # --- analytics
    def test_analytics_and_hotspots(self):
        self.report()
        self.report(category="garbage", latitude=LAT + 0.0003)
        self.report(category="pothole", latitude=LAT + 0.003, force="1")  # next grid cell over
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get("/api/analytics/").status_code, 403)
        self.client.force_authenticate(self.admin)
        r = self.client.get("/api/analytics/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["total"], 3)
        self.assertEqual(r.data["by_category"]["pothole"], 2)
        self.assertEqual(len(r.data["daily"]), 30)
        self.assertGreaterEqual(len(self.client.get("/api/hotspots/").data), 1)
