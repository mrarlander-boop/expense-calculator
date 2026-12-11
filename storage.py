"""Работа с CSV-файлами расходов и месячного бюджета."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from models import (
    EXPENSE_CATEGORIES,
    Expense,
    PAYMENT_METHODS,
    parse_date_strict,
)


BASE_DIR = Path(__file__).resolve().parent
EXPENSES_CSV = BASE_DIR / "expenses.csv"
BUDGET_CSV = BASE_DIR / "budget.csv"

EXPENSE_FIELDS = [
    "expense_id",
    "title",
    "category",
    "amount",
    "date",
    "payment_method",
    "note",
]


def save_expenses_and_budget(
    expenses: Iterable[Expense],
    budget: float,
    expenses_path: Path = EXPENSES_CSV,
    budget_path: Path = BUDGET_CSV,
) -> None:
    """Сохраняет расходы и установленный месячный бюджет в CSV-файлы."""
    try:
        expenses_path.parent.mkdir(parents=True, exist_ok=True)
        with expenses_path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=EXPENSE_FIELDS, delimiter=";")
            writer.writeheader()
            for exp in expenses:
                writer.writerow(
                    {
                        "expense_id": exp.expense_id,
                        "title": exp.title,
                        "category": exp.category,
                        "amount": f"{exp.amount:.2f}",
                        "date": exp.date,
                        "payment_method": exp.payment_method,
                        "note": exp.note,
                    }
                )

        budget_path.parent.mkdir(parents=True, exist_ok=True)
        with budget_path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["monthly_budget"], delimiter=";")
            writer.writeheader()
            writer.writerow({"monthly_budget": f"{budget:.2f}"})
    except OSError as exc:
        raise RuntimeError(f"Ошибка записи данных в CSV: {exc}") from exc


def load_expenses_and_budget(
    expenses_path: Path = EXPENSES_CSV,
    budget_path: Path = BUDGET_CSV,
) -> tuple[list[Expense], float]:
    """Загружает расходы и месячный бюджет из CSV-файлов."""
    expenses: list[Expense] = []
    budget: float = 0.0

    if expenses_path.exists():
        try:
            with expenses_path.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh, delimiter=";")
                if reader.fieldnames is None or not set(EXPENSE_FIELDS).issubset(
                    set(reader.fieldnames)
                ):
                    raise ValueError(
                        "Некорректная структура заголовков файла расходов."
                    )
                for row in reader:
                    raw_id = (row.get("expense_id") or "").strip()
                    title = (row.get("title") or "").strip()
                    raw_amount = (row.get("amount") or "").strip()
                    category = (row.get("category") or "").strip()
                    date_str = (row.get("date") or "").strip()
                    payment = (row.get("payment_method") or "").strip()
                    note = (row.get("note") or "").strip()

                    if not raw_id and not title:
                        continue

                    exp_id = int(raw_id)
                    amount = round(float(raw_amount.replace(",", ".")), 2)
                    if amount <= 0:
                        raise ValueError(f"Некорректная сумма в записи №{exp_id}.")
                    if parse_date_strict(date_str) is None:
                        raise ValueError(f"Некорректная дата в записи №{exp_id}.")
                    if category not in EXPENSE_CATEGORIES:
                        category = "Другие расходы"
                    if payment not in PAYMENT_METHODS:
                        payment = PAYMENT_METHODS[0]

                    expenses.append(
                        Expense(
                            expense_id=exp_id,
                            title=title,
                            amount=amount,
                            category=category,
                            date=date_str,
                            payment_method=payment,
                            note=note,
                        )
                    )
        except (OSError, ValueError, csv.Error) as exc:
            raise RuntimeError(f"Ошибка загрузки расходов из {expenses_path}: {exc}") from exc

    if budget_path.exists():
        try:
            with budget_path.open("r", encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh, delimiter=";")
                for row in reader:
                    raw_b = (row.get("monthly_budget") or "").strip()
                    if raw_b:
                        val = round(float(raw_b.replace(",", ".")), 2)
                        if val < 0:
                            raise ValueError("Бюджет не может быть отрицательным.")
                        budget = val
                        break
        except (OSError, ValueError, csv.Error) as exc:
            raise RuntimeError(f"Ошибка загрузки бюджета из {budget_path}: {exc}") from exc

    return expenses, budget
