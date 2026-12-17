"""User-visible category changes must keep financial history intact."""

import json
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from budget.models import Category, Transaction


class CategoryManagementTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="one@example.com", password="password")
        self.other = User.objects.create_user(username="two@example.com", password="password")
        self.client.force_login(self.user)
        self.client.get("/api/categories/")
        self.food = Category.objects.get(owner=self.user, default_key="groceries")

    def test_removed_category_disappears_but_history_and_totals_remain(self):
        entry = Transaction.objects.create(
            owner=self.user, category=self.food, amount="150.50", occurred_on=date.today()
        )
        self.assertEqual(self.client.delete(f"/api/categories/{self.food.id}/").status_code, 200)
        listed = self.client.get("/api/categories/").json()["categories"]
        self.assertNotIn(self.food.id, [item["id"] for item in listed])
        self.assertEqual(
            self.client.post(
                "/api/transactions/",
                data=json.dumps(
                    {
                        "category_id": self.food.id,
                        "amount": "10",
                        "occurred_on": date.today().isoformat(),
                    }
                ),
                content_type="application/json",
            ).status_code,
            400,
        )
        history = self.client.get("/api/transactions/").json()["transactions"]
        self.assertEqual(history[0]["id"], entry.id)
        self.assertEqual(history[0]["category"], "Продукты")
        self.assertEqual(Decimal(self.client.get("/api/summary/").json()["expense"]), 150.5)

        restored = self.client.post(
            "/api/categories/",
            data=json.dumps({"name": "Продукты", "kind": "expense", "color": "#123ABC"}),
            content_type="application/json",
        )
        self.assertEqual(restored.status_code, 201)
        self.assertEqual(restored.json()["category"]["id"], self.food.id)

    def test_editing_used_category_changes_name_not_financial_type(self):
        Transaction.objects.create(
            owner=self.user, category=self.food, amount="20", occurred_on=date.today()
        )
        changed = self.client.patch(
            f"/api/categories/{self.food.id}/",
            data=json.dumps({"name": "Еда", "color": "#223344"}),
            content_type="application/json",
        )
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(
            self.client.get("/api/transactions/").json()["transactions"][0]["category"], "Еда"
        )
        self.assertEqual(
            self.client.patch(
                f"/api/categories/{self.food.id}/",
                data=json.dumps({"kind": "income"}),
                content_type="application/json",
            ).status_code,
            409,
        )
        self.food.refresh_from_db()
        self.assertEqual(self.food.kind, Category.EXPENSE)
        self.client.get("/api/categories/")
        self.assertEqual(
            Category.objects.filter(owner=self.user, default_key="groceries").count(), 1
        )

    def test_other_users_and_shared_categories_cannot_be_changed(self):
        foreign = Category.objects.create(owner=self.other, name="Чужая", kind=Category.EXPENSE)
        shared = Category.objects.create(name="Общая", kind=Category.EXPENSE)
        for item in (foreign, shared):
            self.assertEqual(self.client.delete(f"/api/categories/{item.id}/").status_code, 404)
            self.assertEqual(
                self.client.patch(
                    f"/api/categories/{item.id}/",
                    data=json.dumps({"name": "Замена"}),
                    content_type="application/json",
                ).status_code,
                404,
            )

    def test_old_shared_category_entries_are_adopted_for_user(self):
        legacy = Category.objects.create(name="Транспорт", kind=Category.EXPENSE)
        entry = Transaction.objects.create(
            owner=self.other, category=legacy, amount="30", occurred_on=date.today()
        )
        self.client.force_login(self.other)
        self.client.get("/api/categories/")
        entry.refresh_from_db()
        self.assertEqual(entry.category.owner_id, self.other.id)
        self.assertEqual(entry.category.default_key, "transport")
        self.assertEqual(Decimal(self.client.get("/api/summary/").json()["expense"]), 30)
