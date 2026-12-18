from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from budget.models import Category, Transaction
from budget.views import DEFAULT_CATEGORIES, ensure_user_categories


class Command(BaseCommand):
    help = "Создать категории и, при указании email, демонстрационные операции пользователя"

    def add_arguments(self, parser):
        parser.add_argument("--email", help="Адрес уже зарегистрированного пользователя")

    def handle(self, *args, **options):
        email = options.get("email")
        if not email:
            self.stdout.write("Для примеров укажите --email после регистрации.")
            return
        user = get_user_model().objects.filter(username__iexact=email).first()
        if user is None:
            raise ValueError("Пользователь с таким адресом не найден.")
        if Transaction.objects.filter(owner=user).exists():
            self.stdout.write("У пользователя уже есть операции; примеры не добавлены.")
            return
        ensure_user_categories(user)
        categories = {
            name: Category.objects.get(owner=user, default_key=key)
            for key, name, _, _ in DEFAULT_CATEGORIES
        }
        today = date.today()
        examples = [
            ("Зарплата", "85000", 1, "Основная работа"),
            ("Подработка", "12500", 4, "Небольшой проект"),
            ("Жильё", "24000", 2, "Аренда квартиры"),
            ("Продукты", "3850", 3, "Покупки на неделю"),
            ("Транспорт", "920", 5, "Проездной"),
            ("Продукты", "2140", 6, "Супермаркет"),
            ("Развлечения", "1600", 7, "Кино и кафе"),
            ("Покупки", "4790", 8, "Для дома"),
        ]
        for name, amount, day, note in examples:
            occurred = today.replace(day=min(day, today.day))
            Transaction.objects.create(
                owner=user,
                category=categories[name],
                amount=Decimal(amount),
                occurred_on=occurred,
                note=note,
            )
        self.stdout.write(self.style.SUCCESS("Созданы категории и 8 демонстрационных операций."))
