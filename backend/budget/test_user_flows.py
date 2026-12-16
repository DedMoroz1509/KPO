"""HTTP user journeys for the features available in the budget prototype."""

import json
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from budget.models import Category, Transaction


def post_json(client, path, data):
    """Send the same JSON and CSRF header as the browser UI."""
    return client.post(
        path,
        data=json.dumps(data),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )


class BrowserLikeJourneyTests(TestCase):
    def test_registration_finance_correction_and_login_round_trip(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.get("/api/bootstrap/").status_code, 200)
        registered = post_json(
            client,
            "/api/auth/register/",
            {"name": "Анна", "email": "anna@example.com", "password": "LongPass789!"},
        )
        self.assertEqual(registered.status_code, 201)
        user = get_user_model().objects.get(username="anna@example.com")
        self.assertTrue(user.check_password("LongPass789!"))
        self.assertNotEqual(user.password, "LongPass789!")

        categories = client.get("/api/categories/").json()["categories"]
        salary = next(item for item in categories if item["name"] == "Зарплата")
        created_category = post_json(
            client,
            "/api/categories/",
            {"name": "Книги", "kind": "expense", "color": "#123ABC"},
        )
        self.assertEqual(created_category.status_code, 201)
        books = created_category.json()["category"]
        month = date.today().strftime("%Y-%m")
        for category_id, amount, note in (
            (salary["id"], "1000.00", "Зарплата"),
            (books["id"], "200.00", "Книга"),
        ):
            response = post_json(
                client,
                "/api/transactions/",
                {
                    "category_id": category_id,
                    "amount": amount,
                    "occurred_on": date.today().isoformat(),
                    "note": note,
                },
            )
            self.assertEqual(response.status_code, 201)

        summary = client.get(f"/api/summary/?month={month}").json()
        self.assertEqual(Decimal(summary["income"]), Decimal("1000"))
        self.assertEqual(Decimal(summary["expense"]), Decimal("200"))
        self.assertEqual(Decimal(summary["current_balance"]), Decimal("800"))
        history = client.get(f"/api/transactions/?month={month}").json()["transactions"]
        self.assertEqual(len(history), 2)
        book_entry = next(item for item in history if item["note"] == "Книга")
        correction = post_json(client, f"/api/transactions/{book_entry['id']}/reverse/", {})
        self.assertEqual(correction.status_code, 201)
        self.assertEqual(
            Decimal(client.get("/api/summary/").json()["current_balance"]),
            Decimal("1000"),
        )
        history = client.get("/api/transactions/").json()["transactions"]
        self.assertEqual(len(history), 3)
        self.assertTrue(next(x for x in history if x["id"] == book_entry["id"])["is_reversed"])
        self.assertTrue(any(x["reverses_id"] == book_entry["id"] for x in history))

        self.assertEqual(post_json(client, "/api/auth/logout/", {}).status_code, 200)
        self.assertEqual(client.get("/api/summary/").status_code, 401)
        signed_in = post_json(
            client,
            "/api/auth/login/",
            {"email": "anna@example.com", "password": "LongPass789!"},
        )
        self.assertEqual(signed_in.status_code, 200)
        self.assertEqual(
            Decimal(client.get("/api/summary/").json()["current_balance"]),
            Decimal("1000"),
        )


class BudgetBoundaryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="one@example.com", email="one@example.com", password="SecurePass123!"
        )
        self.other = User.objects.create_user(
            username="two@example.com", email="two@example.com", password="SecurePass456!"
        )
        self.salary = Category.objects.create(
            name="Зарплата", kind=Category.INCOME, color="#30B88D"
        )
        self.food = Category.objects.create(name="Продукты", kind=Category.EXPENSE, color="#8B7EF5")
        self.client.force_login(self.user)

    def test_other_users_category_cannot_be_used_or_seen(self):
        foreign = Category.objects.create(owner=self.other, name="Чужая", kind=Category.EXPENSE)
        visible = self.client.get("/api/categories/").json()["categories"]
        self.assertNotIn(foreign.id, [item["id"] for item in visible])
        response = self.client.post(
            "/api/transactions/",
            data=json.dumps(
                {
                    "category_id": foreign.id,
                    "amount": "10.00",
                    "occurred_on": date.today().isoformat(),
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Transaction.objects.exists())

    def test_future_operation_does_not_change_current_balance(self):
        future = date.today() + timedelta(days=40)
        Transaction.objects.create(
            owner=self.user,
            category=self.salary,
            amount="500.00",
            occurred_on=date.today(),
        )
        Transaction.objects.create(
            owner=self.user,
            category=self.food,
            amount="40.00",
            occurred_on=future,
        )
        summary = self.client.get(f"/api/summary/?month={future:%Y-%m}").json()
        self.assertEqual(Decimal(summary["expense"]), Decimal("40"))
        self.assertEqual(Decimal(summary["current_balance"]), Decimal("500"))
        history = self.client.get(f"/api/transactions/?month={future:%Y-%m}").json()["transactions"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["occurred_on"], future.isoformat())

    def test_invalid_operation_cannot_change_balance(self):
        for amount, occurred_on, category_id in (
            ("-1", date.today().isoformat(), self.food.id),
            ("1.234", date.today().isoformat(), self.food.id),
            ("10", "wrong-date", self.food.id),
            ("10", date.today().isoformat(), 999999),
        ):
            with self.subTest(amount=amount, occurred_on=occurred_on, category_id=category_id):
                response = self.client.post(
                    "/api/transactions/",
                    data=json.dumps(
                        {
                            "category_id": category_id,
                            "amount": amount,
                            "occurred_on": occurred_on,
                        }
                    ),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)
        self.assertFalse(Transaction.objects.exists())
        self.assertEqual(
            Decimal(self.client.get("/api/summary/").json()["current_balance"]),
            Decimal("0"),
        )

    def test_duplicate_category_and_bad_month_are_rejected(self):
        duplicate = self.client.post(
            "/api/categories/",
            data=json.dumps({"name": "пРоДуКтЫ", "kind": "expense", "color": "#123ABC"}),
            content_type="application/json",
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(self.client.get("/api/summary/?month=2026-13").status_code, 400)
        self.assertEqual(self.client.get("/api/transactions/?month=bad").status_code, 400)

    def test_reversing_expense_creates_income_without_deleting_history(self):
        original = Transaction.objects.create(
            owner=self.user,
            category=self.food,
            amount="65.00",
            occurred_on=date.today(),
            note="Покупка",
        )
        response = self.client.post(f"/api/transactions/{original.id}/reverse/")
        self.assertEqual(response.status_code, 201)
        correction = Transaction.objects.get(reverses=original)
        self.assertEqual(correction.category.kind, Category.INCOME)
        self.assertEqual(Transaction.objects.count(), 2)
        self.assertEqual(
            Decimal(self.client.get("/api/summary/").json()["current_balance"]),
            Decimal("0"),
        )
        self.assertEqual(
            self.client.post(f"/api/transactions/{correction.id}/reverse/").status_code,
            409,
        )

    def test_expense_breakdown_uses_only_this_users_operations(self):
        books = Category.objects.create(
            owner=self.user, name="Книги", kind=Category.EXPENSE, color="#123ABC"
        )
        for owner, category, amount in (
            (self.user, self.food, "20.00"),
            (self.user, books, "30.00"),
            (self.other, self.food, "70.00"),
        ):
            Transaction.objects.create(
                owner=owner,
                category=category,
                amount=amount,
                occurred_on=date.today(),
            )
        result = self.client.get("/api/summary/").json()
        self.assertEqual(Decimal(result["expense"]), Decimal("50"))
        by_name = {row["name"]: Decimal(row["total"]) for row in result["breakdown"]}
        self.assertEqual(by_name, {"Книги": Decimal("30"), "Продукты": Decimal("20")})
