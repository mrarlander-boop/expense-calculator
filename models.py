"""Модели данных, валидация, статистика и фильтрация для «Калькулятора расходов»."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable


EXPENSE_CATEGORIES: tuple[str, ...] = (
    "Продукты",
    "Транспорт",
    "Коммунальные услуги",
    "Развлечения",
    "Образование",
    "Здоровье",
    "Одежда",
    "Другие расходы",
)

PAYMENT_METHODS: tuple[str, ...] = (
    "Наличные",
    "Банковская карта",
    "Перевод",
    "Электронный кошелёк",
)

DATE_FORMAT = "%d.%m.%Y"


@dataclass
class Expense:
    """Запись о расходе."""

    expense_id: int
    title: str
    amount: float
    category: str
    date: str
    payment_method: str
    note: str = ""


@dataclass
class ExpenseStats:
    """Сводная статистика по расходам и бюджету."""

    count: int
    total_amount: float
    average_amount: float
    max_expense: Expense | None
    min_expense: Expense | None
    budget: float
    remaining: float
    is_over_budget: bool


@dataclass
class CategoryStat:
    """Статистика расходов по одной категории."""

    category: str
    total_amount: float
    percentage: float
    count: int


def parse_date_strict(date_str: str) -> datetime | None:
    """Парсит дату формата ДД.ММ.ГГГГ; возвращает None при ошибке."""
    cleaned = date_str.strip()
    if not cleaned:
        return None
    try:
        return datetime.strptime(cleaned, DATE_FORMAT)
    except ValueError:
        return None


def parse_positive_amount(raw: str, field_name: str = "Сумма") -> tuple[float | None, str | None]:
    """Проверяет, что строка является положительным числом (> 0)."""
    text = raw.strip().replace(",", ".").replace(" ", "")
    if not text:
        return None, f"Поле «{field_name}» не может быть пустым."
    try:
        val = float(text)
    except ValueError:
        return None, f"Поле «{field_name}» должно быть числом."
    if val <= 0:
        return None, f"Поле «{field_name}» должно быть положительным числом (> 0)."
    return round(val, 2), None


def parse_non_negative_amount(raw: str, field_name: str = "Бюджет") -> tuple[float | None, str | None]:
    """Проверяет, что строка является неотрицательным числом (>= 0)."""
    text = raw.strip().replace(",", ".").replace(" ", "")
    if not text:
        return None, f"Поле «{field_name}» не может быть пустым."
    try:
        val = float(text)
    except ValueError:
        return None, f"Поле «{field_name}» должно быть числом."
    if val < 0:
        return None, f"Поле «{field_name}» не может быть отрицательным."
    return round(val, 2), None


def validate_expense_fields(
    *,
    title: str,
    amount_raw: str,
    category: str,
    date_raw: str,
    payment_method: str,
) -> tuple[float | None, list[str]]:
    """Проверяет все обязательные поля расхода."""
    errors: list[str] = []

    if not title.strip():
        errors.append("Поле «Название» не должно быть пустым.")

    amount, amount_err = parse_positive_amount(amount_raw, "Сумма")
    if amount_err:
        errors.append(amount_err)

    if category not in EXPENSE_CATEGORIES:
        errors.append("Выберите корректную категорию из списка.")

    if parse_date_strict(date_raw) is None:
        errors.append("Введите корректную дату в формате ДД.ММ.ГГГГ (например, 11.12.2026).")

    if payment_method not in PAYMENT_METHODS:
        errors.append("Выберите корректный способ оплаты из списка.")

    if errors:
        return None, errors
    return amount, []


def calculate_statistics(expenses: Iterable[Expense], budget: float) -> ExpenseStats:
    """Рассчитывает общую статистику и остаток бюджета."""
    items = list(expenses)
    count = len(items)
    total = round(sum(e.amount for e in items), 2)
    avg = round(total / count, 2) if count > 0 else 0.0
    max_exp = max(items, key=lambda e: e.amount) if items else None
    min_exp = min(items, key=lambda e: e.amount) if items else None
    remaining = round(budget - total, 2)
    is_over = remaining < 0

    return ExpenseStats(
        count=count,
        total_amount=total,
        average_amount=avg,
        max_expense=max_exp,
        min_expense=min_exp,
        budget=budget,
        remaining=remaining,
        is_over_budget=is_over,
    )


def calculate_category_statistics(expenses: Iterable[Expense]) -> list[CategoryStat]:
    """Рассчитывает сумму и процент расходов для каждой категории."""
    items = list(expenses)
    grand_total = sum(e.amount for e in items)

    sums: dict[str, float] = {cat: 0.0 for cat in EXPENSE_CATEGORIES}
    counts: dict[str, int] = {cat: 0 for cat in EXPENSE_CATEGORIES}
    for exp in items:
        sums[exp.category] = sums.get(exp.category, 0.0) + exp.amount
        counts[exp.category] = counts.get(exp.category, 0) + 1

    result: list[CategoryStat] = []
    for cat in EXPENSE_CATEGORIES:
        cat_sum = round(sums[cat], 2)
        pct = round((cat_sum / grand_total) * 100, 1) if grand_total > 0 else 0.0
        result.append(
            CategoryStat(
                category=cat,
                total_amount=cat_sum,
                percentage=pct,
                count=counts[cat],
            )
        )
    result.sort(key=lambda c: c.total_amount, reverse=True)
    return result


def generate_next_id(expenses: Iterable[Expense]) -> int:
    """Генерирует следующий порядковый номер расхода."""
    ids = [e.expense_id for e in expenses]
    return (max(ids) + 1) if ids else 1
