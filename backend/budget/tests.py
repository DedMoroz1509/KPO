import json
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase

from .domain import parse_positive_amount
from .models import Category, Transaction


class AmountValidationTests(SimpleTestCase):
    def test_accepts_kopecks_and_upper_boundary(self):
        self.assertEqual(parse_positive_amount("0.01"), Decimal("0.01"))
        self.assertEqual(parse_positive_amount("9999999999.99"), Decimal("9999999999.99"))

    def test_rejects_non_money_values(self):
        for value in (None, True, "", "0", "-1", "1.234", "NaN", "Infinity", "10000000000"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_positive_amount(value)


class BudgetApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="one@example.com", email="one@example.com", password="SecurePass123!"
        )
        self.other = User.objects.create_user(
            username="two@example.com", email="two@example.com", password="SecurePass456!"
        )
        self.food = Category.objects.create(name="Продукты", kind="expense", color="#8B7EF5")
        self.salary = Category.objects.create(name="Зарплата", kind="income", color="#30B88D")
        self.client.force_login(self.user)

    def test_create_transaction_and_current_balance(self):
        today = date.today()
        response = self.client.post(
            "/api/transactions/",
            data=json.dumps(
                {
                    "category_id": self.food.id,
                    "amount": "120.50",
                    "occurred_on": today.isoformat(),
                    "note": "Обед",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        summary = self.client.get(f"/api/summary/?month={today:%Y-%m}").json()
        self.assertEqual(summary["expense"], "120.5")
        self.assertEqual(summary["current_balance"], "-120.5")
        self.assertEqual(summary["count"], 1)

    def test_rejects_invalid_amount(self):
        response = self.client.post(
            "/api/transactions/",
            data=json.dumps(
                {
                    "category_id": self.food.id,
                    "amount": "-10",
                    "occurred_on": date.today().isoformat(),
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Transaction.objects.count(), 0)

    def test_rejects_bad_category_color(self):
        response = self.client.post(
            "/api/categories/",
            data=json.dumps(
                {
                    "name": "Тест",
                    "kind": "expense",
                    "color": "red",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_users_cannot_see_or_reverse_others_transactions(self):
        item = Transaction.objects.create(
            owner=self.other, category=self.salary, amount="100", occurred_on=date.today()
        )
        self.assertEqual(self.client.get("/api/transactions/").json()["transactions"], [])
        self.assertEqual(self.client.post(f"/api/transactions/{item.id}/reverse/").status_code, 404)
        self.assertTrue(Transaction.objects.filter(pk=item.id).exists())

    def test_reversal_preserves_history_and_restores_balance(self):
        item = Transaction.objects.create(
            owner=self.user, category=self.salary, amount="100", occurred_on=date.today()
        )
        response = self.client.post(f"/api/transactions/{item.id}/reverse/")
        self.assertEqual(response.status_code, 201)
        correction = Transaction.objects.get(reverses=item)
        item.refresh_from_db()
        self.assertEqual(correction.amount, item.amount)
        self.assertEqual(correction.category.kind, "expense")
        self.assertEqual(Transaction.objects.filter(owner=self.user).count(), 2)
        history = self.client.get("/api/transactions/").json()["transactions"]
        original_row = next(row for row in history if row["id"] == item.id)
        correction_row = next(row for row in history if row["id"] == correction.id)
        self.assertTrue(original_row["is_reversed"])
        self.assertEqual(correction_row["reverses_id"], item.id)
        summary = self.client.get("/api/summary/").json()
        self.assertEqual(summary["current_balance"], "0")
        self.assertEqual(self.client.post(f"/api/transactions/{item.id}/reverse/").status_code, 409)
        self.assertEqual(self.client.delete(f"/api/transactions/{item.id}/").status_code, 404)

    def test_unauthenticated_budget_is_rejected(self):
        self.client.logout()
        self.assertEqual(self.client.get("/api/summary/").status_code, 401)
        self.assertEqual(self.client.get("/api/transactions/").status_code, 401)

    def test_registration_password_hash_login_and_logout(self):
        client = Client()
        response = client.post(
            "/api/auth/register/",
            data=json.dumps(
                {
                    "name": "Анна",
                    "email": "anna@example.com",
                    "password": "LongPass789!",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="anna@example.com")
        self.assertNotEqual(user.password, "LongPass789!")
        self.assertTrue(user.check_password("LongPass789!"))
        self.assertEqual(client.get("/api/auth/me/").json()["user"]["name"], "Анна")
        self.assertEqual(client.post("/api/auth/logout/").status_code, 200)
        self.assertEqual(client.get("/api/auth/me/").status_code, 401)
        self.assertEqual(
            client.post(
                "/api/auth/login/",
                data=json.dumps(
                    {
                        "email": "anna@example.com",
                        "password": "LongPass789!",
                    }
                ),
                content_type="application/json",
            ).status_code,
            200,
        )

    def test_rejects_weak_password_and_duplicate_email(self):
        client = Client()
        weak = client.post(
            "/api/auth/register/",
            data=json.dumps(
                {
                    "name": "Анна",
                    "email": "anna@example.com",
                    "password": "123",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(weak.status_code, 400)
        duplicate = client.post(
            "/api/auth/register/",
            data=json.dumps(
                {
                    "name": "Другой",
                    "email": "ONE@example.com",
                    "password": "LongPass789!",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(duplicate.status_code, 400)

    def test_common_password_is_allowed_in_local_prototype(self):
        response = Client().post(
            "/api/auth/register/",
            data=json.dumps(
                {
                    "name": "Тест",
                    "email": "simple@example.com",
                    "password": "password",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)

    def test_csrf_required_for_mutation(self):
        client = Client(enforce_csrf_checks=True)
        bootstrap = client.get("/api/bootstrap/")
        self.assertIn("csrf_token", bootstrap.json())
        response = client.post(
            "/api/auth/login/",
            data=json.dumps(
                {
                    "email": "one@example.com",
                    "password": "SecurePass123!",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response["Content-Type"].startswith("application/json"))
