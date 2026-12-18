from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    INCOME = "income"
    EXPENSE = "expense"
    KINDS = [(INCOME, "Доход"), (EXPENSE, "Расход")]

    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=7, choices=KINDS)
    color = models.CharField(max_length=7, default="#6C63FF")
    archived = models.BooleanField(default=False)
    default_key = models.CharField(max_length=32, null=True, blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="budget_categories",
    )

    class Meta:
        ordering = ["kind", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name", "kind"], name="unique_owner_category_name_kind"
            ),
            models.UniqueConstraint(
                fields=["owner", "default_key"],
                condition=models.Q(owner__isnull=False, default_key__isnull=False),
                name="unique_owner_default_category",
            ),
        ]

    def __str__(self):
        return self.name


class Transaction(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="budget_transactions",
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="transactions")
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)]
    )
    occurred_on = models.DateField()
    note = models.CharField(max_length=160, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reverses = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="reversal"
    )

    class Meta:
        ordering = ["-occurred_on", "-id"]

    def clean(self):
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({"amount": "Сумма должна быть больше нуля."})

    def __str__(self):
        return f"{self.category}: {self.amount}"


class BudgetLimit(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budget_limits"
    )
    month = models.DateField()
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )

    class Meta:
        ordering = ["-month"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "month"], name="unique_owner_budget_month")
        ]
