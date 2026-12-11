"""Окно Toplevel для отображения статистики расходов по категориям."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Iterable

from models import Expense, calculate_category_statistics


def _fmt_money(amount: float) -> str:
    return f"{amount:,.2f} тг".replace(",", " ")


class CategoryStatsWindow(tk.Toplevel):
    """Отдельное окно Toplevel со статистикой расходов по категориям."""

    def __init__(self, parent: tk.Misc, expenses: Iterable[Expense]) -> None:
        super().__init__(parent)
        self.expenses = list(expenses)
        self.title("Статистика по категориям")
        self.geometry("620x420")
        self.minsize(520, 340)
        self.transient(parent)
        self.grab_set()
        self._build_ui()

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        total_sum = sum(e.amount for e in self.expenses)
        ttk.Label(
            container,
            text=f"Распределение расходов по категориям (всего: {_fmt_money(total_sum)})",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor=tk.W, pady=(0, 8))

        table_frame = ttk.Frame(container)
        table_frame.pack(fill=tk.BOTH, expand=True)

        cols = ("category", "count", "amount", "percent")
        tree = ttk.Treeview(table_frame, columns=cols, show="headings")
        tree.heading("category", text="Категория")
        tree.heading("count", text="Записей")
        tree.heading("amount", text="Сумма")
        tree.heading("percent", text="Доля (%)")

        tree.column("category", width=210, anchor=tk.W)
        tree.column("count", width=90, anchor=tk.CENTER)
        tree.column("amount", width=150, anchor=tk.E)
        tree.column("percent", width=110, anchor=tk.E)

        scroll_y = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll_y.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)

        stats = calculate_category_statistics(self.expenses)
        for item in stats:
            tree.insert(
                "",
                tk.END,
                values=(
                    item.category,
                    item.count,
                    _fmt_money(item.total_amount),
                    f"{item.percentage:.1f}%",
                ),
            )

        ttk.Button(container, text="Закрыть", command=self.destroy).pack(
            anchor=tk.E, pady=(10, 0)
        )
