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
