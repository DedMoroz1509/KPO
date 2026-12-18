"""Monthly spending limits use real expenses and belong to one account."""

import json
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from budget.models import Category, Transaction


class BudgetLimitTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="one@example.com", password="password")
        self.other = User.objects.create_user(username="two@example.com", password="password")
        self.expense = Category.objects.create(owner=self.user, name="Еда", kind="expense")
        self.client.force_login(self.user)

    def put_limit(self, month, amount):
        return self.client.put(
            "/api/budget/",
            data=json.dumps({"month": month, "amount": amount}),
            content_type="application/json",
        )

    def test_limit_remaining_and_months(self):
        self.assertEqual(self.put_limit("2026-12", "1000.00").status_code, 200)
        Transaction.objects.create(
            owner=self.user, category=self.expense, amount="300.25", occurred_on=date(2026, 12, 4)
        )
        december = self.client.get("/api/summary/?month=2026-12").json()
        self.assertEqual(Decimal(december["budget_spent"]), Decimal("300.25"))
        self.assertEqual(Decimal(december["budget_remaining"]), Decimal("699.75"))
        self.assertIsNone(self.client.get("/api/summary/?month=2027-01").json()["budget_limit"])
        self.assertEqual(self.put_limit("2026-12", "200").status_code, 200)
        self.assertEqual(
            Decimal(self.client.get("/api/summary/?month=2026-12").json()["budget_remaining"]),
            Decimal("-100.25"),
        )

    def test_exceeded_limit_and_reversal(self):
        self.put_limit("2026-12", "100")
        entry = Transaction.objects.create(
            owner=self.user, category=self.expense, amount="150", occurred_on=date(2026, 12, 3)
        )
        summary = self.client.get("/api/summary/?month=2026-12").json()
        self.assertEqual(Decimal(summary["budget_remaining"]), Decimal("-50"))
        self.assertEqual(
            self.client.post(f"/api/transactions/{entry.id}/reverse/").status_code, 201
        )
        summary = self.client.get("/api/summary/?month=2026-12").json()
        self.assertEqual(Decimal(summary["budget_spent"]), Decimal("0"))
        self.assertEqual(Decimal(summary["budget_remaining"]), Decimal("100"))

    def test_validation_deletion_and_account_isolation(self):
        for month, amount in (
            ("2026-13", "10"),
            ("2026-1", "10"),
            ("2026-12", "0"),
            ("2026-12", "1.234"),
        ):
            self.assertEqual(self.put_limit(month, amount).status_code, 400)
        self.put_limit("2026-12", "250")
        self.client.force_login(self.other)
        self.assertIsNone(self.client.get("/api/budget/?month=2026-12").json()["amount"])
        self.assertEqual(self.client.delete("/api/budget/?month=2026-12").status_code, 200)
        self.client.force_login(self.user)
        self.assertEqual(
            Decimal(self.client.get("/api/budget/?month=2026-12").json()["amount"]), 250
        )
        self.assertEqual(self.client.delete("/api/budget/?month=2026-12").status_code, 200)
        self.assertIsNone(self.client.get("/api/summary/?month=2026-12").json()["budget_limit"])
