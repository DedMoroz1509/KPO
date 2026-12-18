"""Overview totals and charts must exclude cancelled entries."""

from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from budget.models import Category, Transaction


class OverviewTests(TestCase):
    def test_reversals_do_not_appear_as_real_income_expense_or_category(self):
        user = get_user_model().objects.create_user(
            username="chart@example.com", password="password"
        )
        income = Category.objects.create(owner=user, name="Работа", kind="income")
        food = Category.objects.create(owner=user, name="Еда", kind="expense")
        books = Category.objects.create(owner=user, name="Книги", kind="expense")
        self.client.force_login(user)
        today = date.today()
        salary = Transaction.objects.create(
            owner=user, category=income, amount="1000", occurred_on=today
        )
        groceries = Transaction.objects.create(
            owner=user, category=food, amount="100", occurred_on=today
        )
        Transaction.objects.create(owner=user, category=books, amount="50", occurred_on=today)
        self.client.post(f"/api/transactions/{salary.id}/reverse/")
        self.client.post(f"/api/transactions/{groceries.id}/reverse/")

        result = self.client.get(f"/api/summary/?month={today:%Y-%m}").json()
        self.assertEqual(Decimal(result["income"]), Decimal("0"))
        self.assertEqual(Decimal(result["expense"]), Decimal("50"))
        self.assertEqual(Decimal(result["balance"]), Decimal("-50"))
        self.assertEqual(Decimal(result["current_balance"]), Decimal("-50"))
        self.assertEqual(
            {row["name"]: Decimal(row["total"]) for row in result["breakdown"]},
            {"Книги": Decimal("50")},
        )

    def test_monthly_history_includes_every_entry_used_in_the_chart(self):
        user = get_user_model().objects.create_user(username="monthly@example.com")
        food = Category.objects.create(owner=user, name="Еда", kind="expense")
        self.client.force_login(user)
        Transaction.objects.bulk_create(
            [
                Transaction(
                    owner=user, category=food, amount="1.00", occurred_on=date(2026, 12, 31)
                )
                for _ in range(501)
            ]
        )
        Transaction.objects.create(
            owner=user, category=food, amount="50", occurred_on=date(2027, 1, 1)
        )
        history = self.client.get("/api/transactions/?month=2026-12").json()["transactions"]
        summary = self.client.get("/api/summary/?month=2026-12").json()
        self.assertEqual(len(history), 501)
        self.assertEqual(sum(Decimal(row["amount"]) for row in history), Decimal("501"))
        self.assertEqual(Decimal(summary["expense"]), Decimal("501"))
