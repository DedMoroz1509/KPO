import json
from datetime import date
from decimal import Decimal
from functools import wraps

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q, Sum
from django.http import HttpResponseNotAllowed, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie

from .domain import parse_positive_amount
from .models import BudgetLimit, Category, Transaction

DEFAULT_CATEGORIES = [
    ("salary", "Зарплата", "income", "#30B88D"),
    ("side_job", "Подработка", "income", "#61B69D"),
    ("groceries", "Продукты", "expense", "#8B7EF5"),
    ("transport", "Транспорт", "expense", "#FFB36B"),
    ("housing", "Жильё", "expense", "#62A6F5"),
    ("shopping", "Покупки", "expense", "#F47E9D"),
    ("leisure", "Развлечения", "expense", "#79B7A8"),
    ("other", "Другое", "expense", "#A1A7B3"),
]


def payload(request):
    try:
        value = json.loads(request.body)
        return value if isinstance(value, dict) else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def only_authenticated(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return error("Войдите в аккаунт.", 401)
        return view(request, *args, **kwargs)

    return wrapped


def user_json(user):
    return {"id": user.id, "name": user.first_name or user.email, "email": user.email}


def ensure_user_categories(user):
    """Give each account editable defaults and adopt its old shared-category entries."""
    with transaction.atomic():
        for key, name, kind, color in DEFAULT_CATEGORIES:
            personal = Category.objects.filter(owner=user, default_key=key).first()
            if personal is None:
                personal = Category.objects.filter(owner=user, name=name, kind=kind).first()
                if personal is None:
                    personal = Category.objects.create(
                        owner=user, default_key=key, name=name, kind=kind, color=color
                    )
                else:
                    personal.default_key = key
                    personal.save(update_fields=["default_key"])
            shared = Category.objects.filter(owner__isnull=True, name=name, kind=kind).first()
            if shared is not None:
                Transaction.objects.filter(owner=user, category=shared).update(category=personal)


def category_json(item):
    return {"id": item.id, "name": item.name, "kind": item.kind, "color": item.color}


def category_values(data, current=None):
    name = str(data.get("name", current.name if current else "")).strip()
    kind = data.get("kind", current.kind if current else None)
    color = str(data.get("color", current.color if current else "#6C63FF"))
    if not name or len(name) > 60 or kind not in (Category.INCOME, Category.EXPENSE):
        raise ValueError("Укажите название до 60 символов и тип категории.")
    if (
        len(color) != 7
        or color[0] != "#"
        or any(c not in "0123456789abcdefABCDEF" for c in color[1:])
    ):
        raise ValueError("Некорректный цвет категории.")
    return name, kind, color


def parse_month(value):
    if not isinstance(value, str) or len(value) != 7 or value[4] != "-":
        raise ValueError("Месяц должен быть в формате ГГГГ-ММ.")
    try:
        result = date(int(value[:4]), int(value[5:]), 1)
    except ValueError as exc:
        raise ValueError("Месяц должен быть в формате ГГГГ-ММ.") from exc
    if result.strftime("%Y-%m") != value:
        raise ValueError("Месяц должен быть в формате ГГГГ-ММ.")
    return result


def conflicting_category(user, name, kind, exclude=None):
    names = (
        Category.objects.filter(owner=user, kind=kind)
        .exclude(pk=exclude)
        .values_list("name", flat=True)
    )
    return any(existing.casefold() == name.casefold() for existing in names)


def transaction_json(item, is_reversed=False):
    return {
        "id": item.id,
        "category_id": item.category_id,
        "category": item.category.name,
        "kind": item.category.kind,
        "color": item.category.color,
        "amount": str(item.amount),
        "occurred_on": item.occurred_on.isoformat(),
        "note": item.note,
        "reverses_id": item.reverses_id,
        "is_reversed": is_reversed,
    }


@ensure_csrf_cookie
def bootstrap(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    return JsonResponse({"status": "ok", "csrf_token": get_token(request)})


def csrf_failure(request, reason=""):
    return error("Не удалось подтвердить сеанс формы. Обновите страницу и попробуйте снова.", 403)


def register(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    data = payload(request)
    if data is None:
        return error("Некорректный JSON.")
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not name or len(name) > 60 or len(email) > 150:
        return error("Укажите имя до 60 символов и адрес почты.")
    try:
        validate_email(email)
    except ValidationError:
        return error("Укажите корректный адрес почты.")
    User = get_user_model()
    if User.objects.filter(username__iexact=email).exists():
        return error("Аккаунт с таким адресом уже существует.")
    candidate = User(username=email, email=email, first_name=name)
    try:
        validate_password(password, candidate)
    except ValidationError as exc:
        return error(" ".join(exc.messages))
    user = User.objects.create_user(username=email, email=email, first_name=name, password=password)
    ensure_user_categories(user)
    login(request, user)
    return JsonResponse({"user": user_json(user)}, status=201)


def sign_in(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    data = payload(request)
    if data is None:
        return error("Некорректный JSON.")
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    user = authenticate(request, username=email, password=password)
    if user is None:
        return error("Неверная почта или пароль.", 401)
    login(request, user)
    return JsonResponse({"user": user_json(user)})


@only_authenticated
def sign_out(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    logout(request)
    return JsonResponse({"signed_out": True})


@only_authenticated
def me(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    return JsonResponse({"user": user_json(request.user)})


@only_authenticated
def profile(request):
    if request.method == "GET":
        return JsonResponse({"user": user_json(request.user)})
    if request.method != "PATCH":
        return HttpResponseNotAllowed(["GET", "PATCH"])
    data = payload(request)
    if data is None:
        return error("Некорректный JSON.")
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    if not name or len(name) > 60 or len(email) > 150:
        return error("Укажите имя до 60 символов и адрес почты.")
    try:
        validate_email(email)
    except ValidationError:
        return error("Укажите корректный адрес почты.")
    User = get_user_model()
    if User.objects.filter(username__iexact=email).exclude(pk=request.user.pk).exists():
        return error("Аккаунт с таким адресом уже существует.", 409)
    request.user.first_name = name
    request.user.email = email
    request.user.username = email
    try:
        with transaction.atomic():
            request.user.save(update_fields=["first_name", "email", "username"])
    except IntegrityError:
        return error("Аккаунт с таким адресом уже существует.", 409)
    return JsonResponse({"user": user_json(request.user)})


@only_authenticated
def categories(request):
    ensure_user_categories(request.user)
    if request.method == "GET":
        items = Category.objects.filter(owner=request.user, archived=False)
        return JsonResponse({"categories": [category_json(item) for item in items]})
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])
    data = payload(request)
    if data is None:
        return error("Некорректный JSON.")
    try:
        name, kind, color = category_values(data)
    except ValueError as exc:
        return error(str(exc))
    if conflicting_category(request.user, name, kind):
        archived = next(
            (
                item
                for item in Category.objects.filter(owner=request.user, kind=kind, archived=True)
                if item.name.casefold() == name.casefold()
            ),
            None,
        )
        if archived is not None:
            archived.archived = False
            archived.name = name
            archived.color = color
            archived.save(update_fields=["archived", "name", "color"])
            return JsonResponse({"category": category_json(archived)}, status=201)
        return error("Такая категория уже существует.")
    item = Category.objects.create(owner=request.user, name=name, kind=kind, color=color)
    return JsonResponse({"category": category_json(item)}, status=201)


@only_authenticated
def category_detail(request, pk):
    if request.method not in ("PATCH", "DELETE"):
        return HttpResponseNotAllowed(["PATCH", "DELETE"])
    item = Category.objects.filter(pk=pk, owner=request.user, archived=False).first()
    if item is None:
        return error("Категория не найдена.", 404)
    if request.method == "DELETE":
        item.archived = True
        item.save(update_fields=["archived"])
        return JsonResponse({"deleted": True})
    data = payload(request)
    if data is None:
        return error("Некорректный JSON.")
    try:
        name, kind, color = category_values(data, item)
    except ValueError as exc:
        return error(str(exc))
    if kind != item.kind and Transaction.objects.filter(category=item).exists():
        return error("Тип категории с операциями менять нельзя.", 409)
    if conflicting_category(request.user, name, kind, exclude=item.pk):
        return error("Такая категория уже существует.")
    item.name, item.kind, item.color = name, kind, color
    item.save(update_fields=["name", "kind", "color"])
    return JsonResponse({"category": category_json(item)})


@only_authenticated
def transactions(request):
    if request.method == "GET":
        items = Transaction.objects.filter(owner=request.user).select_related("category")
        month = request.GET.get("month")
        if month:
            try:
                year, number = map(int, month.split("-"))
                date(year, number, 1)
            except (ValueError, TypeError):
                return error("Месяц должен быть в формате ГГГГ-ММ.")
            items = items.filter(occurred_on__year=year, occurred_on__month=number)
        # The monthly chart and history must cover the same entries as the summary.
        corrections = Transaction.objects.filter(owner=request.user, reverses_id=OuterRef("pk"))
        items = items.annotate(is_reversed=Exists(corrections))
        page = items if month else items[:500]
        return JsonResponse(
            {"transactions": [transaction_json(item, item.is_reversed) for item in page]}
        )
    if request.method != "POST":
        return HttpResponseNotAllowed(["GET", "POST"])
    data = payload(request)
    if data is None:
        return error("Некорректный JSON.")
    try:
        category = Category.objects.get(
            Q(owner__isnull=True) | Q(owner=request.user),
            pk=data.get("category_id"),
            archived=False,
        )
        amount = parse_positive_amount(data.get("amount"))
        occurred_on = date.fromisoformat(str(data.get("occurred_on", "")))
    except (Category.DoesNotExist, ValueError, TypeError, OverflowError):
        return error("Проверьте категорию, сумму и дату.")
    note = str(data.get("note", "")).strip()
    if len(note) > 160:
        return error(
            "Укажите положительную сумму с точностью до копеек и примечание до 160 символов."
        )
    item = Transaction.objects.create(
        owner=request.user, category=category, amount=amount, occurred_on=occurred_on, note=note
    )
    return JsonResponse({"transaction": transaction_json(item)}, status=201)


@only_authenticated
def reverse_transaction(request, pk):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    original = (
        Transaction.objects.filter(pk=pk, owner=request.user).select_related("category").first()
    )
    if original is None:
        return error("Операция не найдена.", 404)
    if original.reverses_id is not None or Transaction.objects.filter(reverses=original).exists():
        return error("Эта операция уже отменена или является корректировкой.", 409)
    opposite_kind = (
        Category.INCOME if original.category.kind == Category.EXPENSE else Category.EXPENSE
    )
    correction_category, _ = Category.objects.get_or_create(
        owner=None, name="Корректировка", kind=opposite_kind, defaults={"color": "#9AA2B4"}
    )
    note = f"Отмена операции #{original.id}: {original.note or original.category.name}"[:160]
    try:
        with transaction.atomic():
            correction = Transaction.objects.create(
                owner=request.user,
                category=correction_category,
                amount=original.amount,
                occurred_on=max(original.occurred_on, date.today()),
                note=note,
                reverses=original,
            )
    except IntegrityError:
        return error("Эта операция уже отменена.", 409)
    return JsonResponse(
        {"transaction": transaction_json(correction), "reversed_id": original.id}, status=201
    )


@only_authenticated
def budget_limit(request):
    if request.method not in ("GET", "PUT", "DELETE"):
        return HttpResponseNotAllowed(["GET", "PUT", "DELETE"])
    data = payload(request) if request.method == "PUT" else None
    if request.method == "PUT" and data is None:
        return error("Некорректный JSON.")
    try:
        month = parse_month(data.get("month") if data is not None else request.GET.get("month", ""))
    except ValueError as exc:
        return error(str(exc))
    if request.method == "GET":
        limit = BudgetLimit.objects.filter(owner=request.user, month=month).first()
        return JsonResponse(
            {"month": month.strftime("%Y-%m"), "amount": str(limit.amount) if limit else None}
        )
    if request.method == "DELETE":
        BudgetLimit.objects.filter(owner=request.user, month=month).delete()
        return JsonResponse({"deleted": True})
    try:
        amount = parse_positive_amount(data.get("amount"))
    except (ValueError, TypeError):
        return error("Укажите положительный лимит с точностью до копеек.")
    BudgetLimit.objects.update_or_create(
        owner=request.user, month=month, defaults={"amount": amount}
    )
    return JsonResponse({"month": month.strftime("%Y-%m"), "amount": str(amount)})


@only_authenticated
def summary(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    month = request.GET.get("month", date.today().strftime("%Y-%m"))
    try:
        month_date = parse_month(month)
    except ValueError as exc:
        return error(str(exc))
    items = Transaction.objects.filter(
        owner=request.user, occurred_on__year=month_date.year, occurred_on__month=month_date.month
    )
    active_items = items.filter(reverses__isnull=True, reversal__isnull=True)
    income = active_items.filter(category__kind=Category.INCOME).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0")
    expense = active_items.filter(category__kind=Category.EXPENSE).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0")
    breakdown = list(
        active_items.filter(category__kind=Category.EXPENSE)
        .values("category__name", "category__color")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    all_items = Transaction.objects.filter(
        owner=request.user,
        occurred_on__lte=date.today(),
        reverses__isnull=True,
        reversal__isnull=True,
    )
    all_income = all_items.filter(category__kind=Category.INCOME).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0")
    all_expense = all_items.filter(category__kind=Category.EXPENSE).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0")
    limit = BudgetLimit.objects.filter(owner=request.user, month=month_date).first()
    budget_spent = expense
    return JsonResponse(
        {
            "month": month,
            "income": str(income),
            "expense": str(expense),
            "balance": str(income - expense),
            "current_balance": str(all_income - all_expense),
            "budget_limit": str(limit.amount) if limit else None,
            "budget_spent": str(budget_spent),
            "budget_remaining": str(limit.amount - budget_spent) if limit else None,
            "count": items.count(),
            "breakdown": [
                {
                    "name": row["category__name"],
                    "color": row["category__color"],
                    "total": str(row["total"]),
                }
                for row in breakdown
            ],
        }
    )
