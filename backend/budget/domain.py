from decimal import Decimal, InvalidOperation

MAX_AMOUNT = Decimal("9999999999.99")


def parse_positive_amount(value):
    if value is None or isinstance(value, bool):
        raise ValueError("Укажите сумму числом.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Укажите сумму числом.") from exc
    if not amount.is_finite() or amount <= 0 or amount > MAX_AMOUNT:
        raise ValueError("Сумма должна быть положительной и не превышать допустимый предел.")
    if amount.as_tuple().exponent < -2:
        raise ValueError("Укажите не более двух знаков после запятой.")
    return amount
