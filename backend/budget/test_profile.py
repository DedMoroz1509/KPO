"""Profile changes persist and keep account ownership intact."""

import json

from django.contrib.auth import get_user_model
from django.test import TestCase


class ProfileTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="old@example.com",
            email="old@example.com",
            first_name="Данил",
            password="password",
        )
        self.other = User.objects.create_user(username="taken@example.com", password="password")
        self.client.force_login(self.user)

    def update_profile(self, name, email):
        return self.client.patch(
            "/api/profile/",
            data=json.dumps({"name": name, "email": email}),
            content_type="application/json",
        )

    def test_edit_persists_after_new_login(self):
        response = self.update_profile("Новое имя", "NEW@example.com")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["email"], "new@example.com")
        self.assertEqual(self.client.get("/api/profile/").json()["user"]["name"], "Новое имя")
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "new@example.com")
        self.client.logout()
        self.assertEqual(
            self.client.post(
                "/api/auth/login/",
                data=json.dumps({"email": "new@example.com", "password": "password"}),
                content_type="application/json",
            ).status_code,
            200,
        )

    def test_bad_or_duplicate_email_does_not_change_account(self):
        for name, email, status in (
            ("Данил", "taken@example.com", 409),
            ("Данил", "not-email", 400),
            ("", "new@example.com", 400),
        ):
            self.assertEqual(self.update_profile(name, email).status_code, status)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "old@example.com")
        self.assertEqual(self.user.first_name, "Данил")

    def test_anonymous_cannot_read_or_change_profile(self):
        self.client.logout()
        self.assertEqual(self.client.get("/api/profile/").status_code, 401)
        self.assertEqual(self.update_profile("Новый", "new@example.com").status_code, 401)
