from django.core.cache import cache
from rest_framework.test import APITestCase

from accounts.models import User

from .models import Category, Complaint

PASSWORD = "Str0ng-pass-123"


class ComplaintFlowTests(APITestCase):
    def setUp(self):
        cache.clear()  # resets the login rate limit between tests
        self.category = Category.objects.create(category_name="Electricity")
        self.user = User.objects.create_user("asha@example.com", "Asha Rao", PASSWORD)
        self.other = User.objects.create_user("ravi@example.com", "Ravi Kumar", PASSWORD)
        self.admin = User.objects.create_superuser("admin@example.com", "Admin", PASSWORD)

    def submit(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/complaints/",
            {"title": "No power", "category": self.category.id, "description": "Since morning"},
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def test_register_and_login(self):
        data = {
            "full_name": "Meena Iyer", "email": "Meena@example.com", "phone": "9876543210",
            "password": PASSWORD, "confirm_password": PASSWORD, "role": "admin",
        }
        response = self.client.post("/api/register/", data)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["role"], "user")
        response = self.client.post("/api/login/", {"email": "meena@example.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 200, response.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.client.get("/api/me/").status_code, 200)
        self.assertEqual(self.client.post("/api/logout/").status_code, 204)
        self.assertEqual(self.client.get("/api/me/").status_code, 401)

    def test_wrong_password_is_rejected(self):
        response = self.client.post("/api/login/", {"email": self.user.email, "password": "wrong"})
        self.assertEqual(response.status_code, 400)

    def test_login_required(self):
        self.assertEqual(self.client.get("/api/complaints/").status_code, 401)

    def test_submit_generates_id_and_history(self):
        data = self.submit()
        self.assertRegex(data["complaint_id"], r"^CMP-\d{6}$")
        self.assertEqual(Complaint.objects.get().history.count(), 1)

    def test_users_cannot_see_others_complaints(self):
        pk = self.submit()["id"]
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/complaints/{pk}/").status_code, 404)
        self.assertEqual(self.client.get("/api/complaints/").data["count"], 0)

    def test_only_admin_updates_status(self):
        pk = self.submit()["id"]
        url = f"/api/complaints/{pk}/status/"
        self.assertEqual(self.client.patch(url, {"status": "resolved"}).status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(url, {"status": "rejected"}).status_code, 400)
        response = self.client.patch(url, {"status": "in_progress", "remarks": "Electrician sent"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["history"]), 2)

    def test_dashboard_counts(self):
        self.submit()
        data = self.client.get("/api/dashboard/").data
        self.assertEqual((data["total"], data["pending"], data["resolved"]), (1, 1, 0))
        self.assertNotIn("total_users", data)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/dashboard/").data["total_users"], 2)

    def test_search_by_complaint_id(self):
        code = self.submit()["complaint_id"]
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/complaints/", {"search": code}).data["count"], 1)
