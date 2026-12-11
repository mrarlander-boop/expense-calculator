"""Тесты для «Калькулятора расходов» (Задание 21: пустые поля, неверная/отрицательная сумма, неверная дата, отсутствие/повреждение файла, превышение бюджета)."""

from __future__ import annotations

from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from app import ExpenseCalculatorApp
from models import (
    EXPENSE_CATEGORIES,
    Expense,
    PAYMENT_METHODS,
    calculate_category_statistics,
    calculate_statistics,
    validate_expense_fields,
)
from storage import load_expenses_and_budget, save_expenses_and_budget
from ui_dialogs import CategoryStatsWindow


class TestValidationAndStats(unittest.TestCase):
    def test_empty_invalid_negative_and_date(self) -> None:
        # Пустые поля
        amt, errs = validate_expense_fields(
            title="",
            amount_raw="",
            category="",
            date_raw="",
            payment_method="",
        )
        self.assertIsNone(amt)
        self.assertEqual(len(errs), 5)

        # Неверная сумма, отрицательная сумма, неверная дата
        for bad_amount in ("abc", "0", "-150"):
            amt2, errs2 = validate_expense_fields(
                title="Обед",
                amount_raw=bad_amount,
                category="Продукты",
                date_raw="31.02.2026",
                payment_method="Наличные",
            )
            self.assertIsNone(amt2)
            self.assertEqual(len(errs2), 2)

        # Корректные данные
        ok_amt, ok_errs = validate_expense_fields(
            title="Обед",
            amount_raw="2500.50",
            category="Продукты",
            date_raw="11.12.2026",
            payment_method="Наличные",
        )
        self.assertEqual(ok_amt, 2500.50)
        self.assertEqual(ok_errs, [])

    def test_statistics_and_budget_overflow(self) -> None:
        expenses = [
            Expense(1, "Обед", 3000, "Продукты", "10.12.2026", "Наличные"),
            Expense(2, "Такси", 1500, "Транспорт", "11.12.2026", "Банковская карта"),
        ]
        stats_ok = calculate_statistics(expenses, budget=5000)
        self.assertEqual(stats_ok.count, 2)
        self.assertEqual(stats_ok.total_amount, 4500)
        self.assertEqual(stats_ok.average_amount, 2250)
        self.assertEqual(stats_ok.remaining, 500)
        self.assertFalse(stats_ok.is_over_budget)
        self.assertEqual(stats_ok.max_expense.title, "Обед")  # type: ignore[union-attr]
        self.assertEqual(stats_ok.min_expense.title, "Такси")  # type: ignore[union-attr]

        stats_over = calculate_statistics(expenses, budget=4000)
        self.assertEqual(stats_over.remaining, -500)
        self.assertTrue(stats_over.is_over_budget)

        cat_stats = calculate_category_statistics(expenses)
        self.assertEqual(len(cat_stats), len(EXPENSE_CATEGORIES))
        self.assertEqual(cat_stats[0].category, "Продукты")
        self.assertAlmostEqual(cat_stats[0].percentage, 66.7, places=1)


class TestCsvStorage(unittest.TestCase):
    def test_missing_corrupted_and_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            exp_path = tmp_dir / "expenses.csv"
            bud_path = tmp_dir / "budget.csv"

            # Отсутствие файлов не вызывает падения
            loaded_exps, loaded_bud = load_expenses_and_budget(exp_path, bud_path)
            self.assertEqual(loaded_exps, [])
            self.assertEqual(loaded_bud, 0.0)

            # Сохранение и чтение
            exps = [
                Expense(1, "Хлеб", 350, "Продукты", "11.12.2026", "Наличные", "утром")
            ]
            save_expenses_and_budget(exps, 50000, exp_path, bud_path)
            loaded2, bud2 = load_expenses_and_budget(exp_path, bud_path)
            self.assertEqual(len(loaded2), 1)
            self.assertEqual(loaded2[0].title, "Хлеб")
            self.assertEqual(bud2, 50000.0)

            # Повреждённый файл вызывает RuntimeError
            exp_path.write_text("bad;header\n1;2\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                load_expenses_and_budget(exp_path, bud_path)


class TestGuiWorkflow(unittest.TestCase):
    def test_app_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            exp_path = tmp_dir / "expenses.csv"
            bud_path = tmp_dir / "budget.csv"

            with patch(
                "app.load_expenses_and_budget",
                side_effect=lambda: load_expenses_and_budget(exp_path, bud_path),
            ), patch(
                "app.save_expenses_and_budget",
                side_effect=lambda e, b: save_expenses_and_budget(
                    e, b, exp_path, bud_path
                ),
            ), patch(
                "app.messagebox.showerror"
            ) as mock_err, patch(
                "app.messagebox.showwarning"
            ) as mock_warn, patch(
                "app.messagebox.showinfo"
            ), patch(
                "app.messagebox.askyesno", return_value=True
            ):
                root = tk.Tk()
                root.withdraw()
                try:
                    app = ExpenseCalculatorApp(root)
                    self.assertEqual(app.root.title(), "Калькулятор расходов")

                    # Пустое добавление -> showerror
                    app._add_expense()
                    self.assertTrue(mock_err.called)

                    # Установка бюджета 5000
                    app.budget_input_var.set("5000")
                    app._set_budget()
                    self.assertEqual(app.monthly_budget, 5000.0)

                    # Добавление расхода 6000 -> превышение бюджета + красный цвет
                    app.title_var.set("Авиабилет")
                    app.amount_var.set("6000")
                    app.category_var.set("Транспорт")
                    app.date_var.set("11.12.2026")
                    app.payment_var.set(PAYMENT_METHODS[1])
                    app._add_expense()

                    self.assertEqual(len(app.expenses), 1)
                    self.assertTrue(mock_warn.called)
                    self.assertEqual(
                        str(app.remaining_label.cget("foreground")), "#b71c1c"
                    )

                    # Редактирование выбранного расхода (снижаем до 3000 -> бюджет в норме)
                    app.tree.selection_set("0")
                    app._load_selected_to_form()
                    app.amount_var.set("3000")
                    app._save_edited_expense()
                    self.assertEqual(app.expenses[0].amount, 3000.0)
                    self.assertEqual(
                        str(app.remaining_label.cget("foreground")), "#1b5e20"
                    )

                    # Окно Toplevel статистики по категориям
                    stats_win = CategoryStatsWindow(root, app.expenses)
                    self.assertEqual(stats_win.title(), "Статистика по категориям")
                    stats_win.destroy()

                    # Поиск и фильтрация
                    app.search_var.set("авиа")
                    app._apply_filters()
                    self.assertEqual(len(app.filtered_expenses), 1)
                    app._show_all()
                    self.assertEqual(len(app.filtered_expenses), 1)

                    # Удаление и очистка данных
                    app.tree.selection_set("0")
                    app._delete_selected()
                    self.assertEqual(len(app.expenses), 0)

                    app._clear_all_data()
                    self.assertEqual(app.monthly_budget, 0.0)
                finally:
                    root.destroy()


if __name__ == "__main__":
    unittest.main()
