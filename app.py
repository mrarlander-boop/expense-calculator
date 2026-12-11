"""Главное графическое приложение «Калькулятор расходов» на Tkinter."""

from __future__ import annotations

from datetime import datetime
import tkinter as tk
from tkinter import messagebox, ttk

from models import (
    DATE_FORMAT,
    EXPENSE_CATEGORIES,
    Expense,
    PAYMENT_METHODS,
    calculate_statistics,
    generate_next_id,
    parse_date_strict,
    parse_non_negative_amount,
    validate_expense_fields,
)
from storage import load_expenses_and_budget, save_expenses_and_budget
from ui_dialogs import CategoryStatsWindow


def _fmt_money(amount: float) -> str:
    return f"{amount:,.2f} тг".replace(",", " ")


class ExpenseCalculatorApp:
    """Основной класс приложения «Калькулятор расходов»."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Калькулятор расходов")
        self.root.geometry("1180x740")
        self.root.minsize(960, 680)

        self.expenses: list[Expense] = []
        self.filtered_expenses: list[Expense] = []
        self.monthly_budget: float = 0.0
        self.editing_expense_id: int | None = None

        self._configure_styles()
        self._init_variables()
        self._build_ui()
        self._load_initial_data()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=24)
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"))
        style.configure("Section.TLabelframe.Label", font=("Segoe UI", 10, "bold"))

    def _init_variables(self) -> None:
        # Форма ввода расхода
        self.title_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.category_var = tk.StringVar(value=EXPENSE_CATEGORIES[0])
        self.date_var = tk.StringVar(value=datetime.now().strftime(DATE_FORMAT))
        self.payment_var = tk.StringVar(value=PAYMENT_METHODS[0])
        self.note_var = tk.StringVar()
        self.form_mode_var = tk.StringVar(value="Режим: добавление нового расхода")

        # Поиск, фильтрация и сортировка
        self.search_var = tk.StringVar()
        self.filter_cat_var = tk.StringVar(value="Все категории")
        self.filter_pay_var = tk.StringVar(value="Все способы")
        self.filter_date_from_var = tk.StringVar()
        self.filter_date_to_var = tk.StringVar()
        self.filter_min_var = tk.StringVar()
        self.filter_max_var = tk.StringVar()
        self.sort_by_var = tk.StringVar(value="Дата")
        self.sort_dir_var = tk.StringVar(value="По убыванию")

        # Бюджет и итоги
        self.budget_input_var = tk.StringVar(value="0")
        self.stat_count_var = tk.StringVar(value="0")
        self.stat_total_var = tk.StringVar(value="0.00 тг")
        self.stat_avg_var = tk.StringVar(value="0.00 тг")
        self.stat_max_var = tk.StringVar(value="—")
        self.stat_min_var = tk.StringVar(value="—")
        self.stat_budget_var = tk.StringVar(value="0.00 тг")
        self.stat_remaining_var = tk.StringVar(value="0.00 тг")

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)
        main.columnconfigure(0, weight=2, minsize=340)
        main.columnconfigure(1, weight=5, minsize=560)
        main.rowconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        # Левая колонка: Форма (верх) + Блок итогов и бюджета (низ)
        form_lf = ttk.LabelFrame(
            main, text="Форма ввода расхода", style="Section.TLabelframe", padding=10
        )
        form_lf.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 8), pady=(0, 8))
        self._build_form_section(form_lf)

        summary_lf = ttk.LabelFrame(
            main, text="Итоги и месячный бюджет", style="Section.TLabelframe", padding=10
        )
        summary_lf.grid(row=1, column=0, sticky=tk.NSEW, padx=(0, 8))
        self._build_summary_section(summary_lf)

        # Правая колонка: Поиск/фильтры/сортировка (верх) + Таблица расходов (низ)
        right_panel = ttk.Frame(main)
        right_panel.grid(row=0, column=1, rowspan=2, sticky=tk.NSEW)
        right_panel.columnconfigure(0, weight=1)
        right_panel.rowconfigure(1, weight=1)

        search_lf = ttk.LabelFrame(
            right_panel,
            text="Поиск, фильтрация и сортировка",
            style="Section.TLabelframe",
            padding=8,
        )
        search_lf.grid(row=0, column=0, sticky=tk.EW, pady=(0, 8))
        self._build_search_section(search_lf)

        table_lf = ttk.LabelFrame(
            right_panel, text="Таблица расходов", style="Section.TLabelframe", padding=8
        )
        table_lf.grid(row=1, column=0, sticky=tk.NSEW)
        self._build_table_section(table_lf)

    def _build_form_section(self, parent: ttk.LabelFrame) -> None:
        parent.columnconfigure(1, weight=1)

        ttk.Label(
            parent,
            textvariable=self.form_mode_var,
            font=("Segoe UI", 9, "italic"),
            foreground="#1a237e",
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))

        ttk.Label(parent, text="Название*:").grid(
            row=1, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Entry(parent, textvariable=self.title_var).grid(
            row=1, column=1, sticky=tk.EW, pady=3
        )

        ttk.Label(parent, text="Сумма (тг)*:").grid(
            row=2, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Entry(parent, textvariable=self.amount_var).grid(
            row=2, column=1, sticky=tk.EW, pady=3
        )

        ttk.Label(parent, text="Категория*:").grid(
            row=3, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Combobox(
            parent,
            textvariable=self.category_var,
            values=EXPENSE_CATEGORIES,
            state="readonly",
        ).grid(row=3, column=1, sticky=tk.EW, pady=3)

        ttk.Label(parent, text="Дата (ДД.ММ.ГГГГ)*:").grid(
            row=4, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Entry(parent, textvariable=self.date_var).grid(
            row=4, column=1, sticky=tk.EW, pady=3
        )

        ttk.Label(parent, text="Способ оплаты*:").grid(
            row=5, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Combobox(
            parent,
            textvariable=self.payment_var,
            values=PAYMENT_METHODS,
            state="readonly",
        ).grid(row=5, column=1, sticky=tk.EW, pady=3)

        ttk.Label(parent, text="Примечание:").grid(
            row=6, column=0, sticky=tk.W, padx=(0, 8), pady=3
        )
        ttk.Entry(parent, textvariable=self.note_var).grid(
            row=6, column=1, sticky=tk.EW, pady=3
        )

        btns = ttk.Frame(parent)
        btns.grid(row=7, column=0, columnspan=2, sticky=tk.EW, pady=(10, 0))
        btns.columnconfigure(0, weight=1)
        btns.columnconfigure(1, weight=1)

        self.add_btn = ttk.Button(
            btns,
            text="Добавить расход",
            style="Accent.TButton",
            command=self._add_expense,
        )
        self.add_btn.grid(row=0, column=0, columnspan=2, sticky=tk.EW, pady=(0, 5))

        self.save_edit_btn = ttk.Button(
            btns,
            text="Сохранить изменения",
            command=self._save_edited_expense,
            state=tk.DISABLED,
        )
        self.save_edit_btn.grid(row=1, column=0, sticky=tk.EW, padx=(0, 4))

        self.cancel_edit_btn = ttk.Button(
            btns,
            text="Отмена / Очистить",
            command=self._reset_form,
        )
        self.cancel_edit_btn.grid(row=1, column=1, sticky=tk.EW, padx=(4, 0))

    def _build_summary_section(self, parent: ttk.LabelFrame) -> None:
        parent.columnconfigure(1, weight=1)

        # Поле ввода месячного бюджета
        budget_frame = ttk.Frame(parent)
        budget_frame.grid(row=0, column=0, columnspan=2, sticky=tk.EW, pady=(0, 8))
        budget_frame.columnconfigure(1, weight=1)

        ttk.Label(budget_frame, text="Месячный бюджет (тг):").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 6)
        )
        ttk.Entry(budget_frame, textvariable=self.budget_input_var, width=14).grid(
            row=0, column=1, sticky=tk.EW, padx=(0, 6)
        )
        ttk.Button(
            budget_frame, text="Установить", command=self._set_budget
        ).grid(row=0, column=2)

        ttk.Separator(parent, orient=tk.HORIZONTAL).grid(
            row=1, column=0, columnspan=2, sticky=tk.EW, pady=(0, 6)
        )

        rows = [
            ("Количество записей:", self.stat_count_var),
            ("Общая сумма расходов:", self.stat_total_var),
            ("Средняя сумма:", self.stat_avg_var),
            ("Самый крупный расход:", self.stat_max_var),
            ("Самый маленький расход:", self.stat_min_var),
            ("Установленный бюджет:", self.stat_budget_var),
        ]
        for idx, (label, var) in enumerate(rows, start=2):
            ttk.Label(parent, text=label).grid(
                row=idx, column=0, sticky=tk.W, pady=2
            )
            ttk.Label(parent, textvariable=var, font=("Segoe UI", 9, "bold")).grid(
                row=idx, column=1, sticky=tk.E, pady=2
            )

        ttk.Label(
            parent, text="Остаток бюджета:", font=("Segoe UI", 10, "bold")
        ).grid(row=8, column=0, sticky=tk.W, pady=(6, 4))
        self.remaining_label = ttk.Label(
            parent,
            textvariable=self.stat_remaining_var,
            font=("Segoe UI", 11, "bold"),
            foreground="#1b5e20",
        )
        self.remaining_label.grid(row=8, column=1, sticky=tk.E, pady=(6, 4))

        action_btns = ttk.Frame(parent)
        action_btns.grid(row=9, column=0, columnspan=2, sticky=tk.EW, pady=(8, 0))
        action_btns.columnconfigure(0, weight=1)
        action_btns.columnconfigure(1, weight=1)

        ttk.Button(
            action_btns,
            text="Статистика по категориям",
            command=self._open_category_stats,
        ).grid(row=0, column=0, sticky=tk.EW, padx=(0, 4))

        ttk.Button(
            action_btns,
            text="Очистить все данные",
            command=self._clear_all_data,
        ).grid(row=0, column=1, sticky=tk.EW, padx=(4, 0))

    def _build_search_section(self, parent: ttk.LabelFrame) -> None:
        parent.columnconfigure(1, weight=2)
        parent.columnconfigure(3, weight=1)
        parent.columnconfigure(5, weight=1)

        # Строка 1: Поиск по названию
        ttk.Label(parent, text="Поиск по названию:").grid(
            row=0, column=0, sticky=tk.W, padx=(0, 4), pady=3
        )
        search_entry = ttk.Entry(parent, textvariable=self.search_var)
        search_entry.grid(row=0, column=1, columnspan=3, sticky=tk.EW, padx=(0, 8), pady=3)
        search_entry.bind("<KeyRelease>", lambda _e: self._apply_filters())

        ttk.Button(parent, text="Найти", command=self._apply_filters).grid(
            row=0, column=4, sticky=tk.EW, padx=(0, 4), pady=3
        )
        ttk.Button(parent, text="Сбросить поиск", command=self._reset_search).grid(
            row=0, column=5, sticky=tk.EW, pady=3
        )

        # Строка 2: Категория, Способ оплаты, Сортировка
        ttk.Label(parent, text="Категория:").grid(
            row=1, column=0, sticky=tk.W, padx=(0, 4), pady=3
        )
        cat_cb = ttk.Combobox(
            parent,
            textvariable=self.filter_cat_var,
            values=("Все категории", *EXPENSE_CATEGORIES),
            state="readonly",
            width=18,
        )
        cat_cb.grid(row=1, column=1, sticky=tk.EW, padx=(0, 8), pady=3)
        cat_cb.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())

        ttk.Label(parent, text="Оплата:").grid(
            row=1, column=2, sticky=tk.W, padx=(0, 4), pady=3
        )
        pay_cb = ttk.Combobox(
            parent,
            textvariable=self.filter_pay_var,
            values=("Все способы", *PAYMENT_METHODS),
            state="readonly",
            width=17,
        )
        pay_cb.grid(row=1, column=3, sticky=tk.EW, padx=(0, 8), pady=3)
        pay_cb.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())

        ttk.Label(parent, text="Сортировка:").grid(
            row=1, column=4, sticky=tk.W, padx=(0, 4), pady=3
        )
        sort_frame = ttk.Frame(parent)
        sort_frame.grid(row=1, column=5, sticky=tk.EW, pady=3)
        sort_cb = ttk.Combobox(
            sort_frame,
            textvariable=self.sort_by_var,
            values=("Дата", "Сумма", "Название", "Категория"),
            state="readonly",
            width=11,
        )
        sort_cb.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        sort_cb.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())
        dir_cb = ttk.Combobox(
            sort_frame,
            textvariable=self.sort_dir_var,
            values=("По убыванию", "По возрастанию"),
            state="readonly",
            width=13,
        )
        dir_cb.pack(side=tk.RIGHT)
        dir_cb.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())

        # Строка 3: Диапазон дат и сумм + Показать все
        range_frame = ttk.Frame(parent)
        range_frame.grid(row=2, column=0, columnspan=6, sticky=tk.EW, pady=(3, 0))

        ttk.Label(range_frame, text="Дата с:").pack(side=tk.LEFT, padx=(0, 3))
        df_e = ttk.Entry(range_frame, textvariable=self.filter_date_from_var, width=10)
        df_e.pack(side=tk.LEFT, padx=(0, 6))
        df_e.bind("<KeyRelease>", lambda _e: self._apply_filters())

        ttk.Label(range_frame, text="по:").pack(side=tk.LEFT, padx=(0, 3))
        dt_e = ttk.Entry(range_frame, textvariable=self.filter_date_to_var, width=10)
        dt_e.pack(side=tk.LEFT, padx=(0, 10))
        dt_e.bind("<KeyRelease>", lambda _e: self._apply_filters())

        ttk.Label(range_frame, text="Сумма от:").pack(side=tk.LEFT, padx=(0, 3))
        min_e = ttk.Entry(range_frame, textvariable=self.filter_min_var, width=9)
        min_e.pack(side=tk.LEFT, padx=(0, 6))
        min_e.bind("<KeyRelease>", lambda _e: self._apply_filters())

        ttk.Label(range_frame, text="до:").pack(side=tk.LEFT, padx=(0, 3))
        max_e = ttk.Entry(range_frame, textvariable=self.filter_max_var, width=9)
        max_e.pack(side=tk.LEFT, padx=(0, 10))
        max_e.bind("<KeyRelease>", lambda _e: self._apply_filters())

        ttk.Button(range_frame, text="Показать все", command=self._show_all).pack(
            side=tk.RIGHT
        )

    def _build_table_section(self, parent: ttk.LabelFrame) -> None:
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)

        cols = ("id", "title", "category", "amount", "date", "payment", "note")
        self.tree = ttk.Treeview(
            parent, columns=cols, show="headings", selectmode="browse"
        )
        headers = {
            "id": ("Номер", 55, tk.CENTER),
            "title": ("Название", 155, tk.W),
            "category": ("Категория", 130, tk.W),
            "amount": ("Сумма", 105, tk.E),
            "date": ("Дата", 95, tk.CENTER),
            "payment": ("Способ оплаты", 135, tk.W),
            "note": ("Примечание", 160, tk.W),
        }
        for col_id, (title, width, anchor) in headers.items():
            self.tree.heading(col_id, text=title)
            self.tree.column(col_id, width=width, minwidth=50, anchor=anchor)

        scroll_y = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=self.tree.yview)
        scroll_x = ttk.Scrollbar(parent, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.tree.grid(row=0, column=0, sticky=tk.NSEW)
        scroll_y.grid(row=0, column=1, sticky=tk.NS)
        scroll_x.grid(row=1, column=0, sticky=tk.EW)

        self.tree.bind("<Double-1>", lambda _e: self._load_selected_to_form())

        table_btns = ttk.Frame(parent)
        table_btns.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(8, 0))
        ttk.Button(
            table_btns,
            text="Редактировать выбранный",
            command=self._load_selected_to_form,
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            table_btns,
            text="Удалить выбранный",
            command=self._delete_selected,
        ).pack(side=tk.LEFT)

    # --- Данные, загрузка и сохранение ---

    def _load_initial_data(self) -> None:
        try:
            self.expenses, self.monthly_budget = load_expenses_and_budget()
        except RuntimeError as exc:
            messagebox.showerror("Ошибка загрузки данных", str(exc), parent=self.root)
            self.expenses, self.monthly_budget = [], 0.0

        self.budget_input_var.set(f"{self.monthly_budget:g}")
        self._apply_filters()
        self._update_summary(warn_if_over=False)

    def _persist_all(self) -> bool:
        try:
            save_expenses_and_budget(self.expenses, self.monthly_budget)
            return True
        except RuntimeError as exc:
            messagebox.showerror("Ошибка сохранения", str(exc), parent=self.root)
            return False

    # --- Добавление, редактирование, удаление ---

    def _add_expense(self) -> None:
        amount, errors = validate_expense_fields(
            title=self.title_var.get(),
            amount_raw=self.amount_var.get(),
            category=self.category_var.get(),
            date_raw=self.date_var.get(),
            payment_method=self.payment_var.get(),
        )
        if errors or amount is None:
            messagebox.showerror(
                "Ошибка проверки данных",
                "\n".join(f"• {e}" for e in errors),
                parent=self.root,
            )
            return

        new_exp = Expense(
            expense_id=generate_next_id(self.expenses),
            title=self.title_var.get().strip(),
            amount=amount,
            category=self.category_var.get(),
            date=self.date_var.get().strip(),
            payment_method=self.payment_var.get(),
            note=self.note_var.get().strip(),
        )
        self.expenses.append(new_exp)
        if not self._persist_all():
            self.expenses.pop()
            return

        self._reset_form()
        self._apply_filters()
        self._update_summary(warn_if_over=True)

    def _load_selected_to_form(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning(
                "Запись не выбрана",
                "Выберите расход в таблице для редактирования.",
                parent=self.root,
            )
            return

        exp = self.filtered_expenses[int(sel[0])]
        self.editing_expense_id = exp.expense_id
        self.title_var.set(exp.title)
        self.amount_var.set(f"{exp.amount:g}")
        self.category_var.set(exp.category)
        self.date_var.set(exp.date)
        self.payment_var.set(exp.payment_method)
        self.note_var.set(exp.note)

        self.form_mode_var.set(f"Режим: редактирование расхода №{exp.expense_id}")
        self.add_btn.configure(state=tk.DISABLED)
        self.save_edit_btn.configure(state=tk.NORMAL)

    def _save_edited_expense(self) -> None:
        if self.editing_expense_id is None:
            return

        amount, errors = validate_expense_fields(
            title=self.title_var.get(),
            amount_raw=self.amount_var.get(),
            category=self.category_var.get(),
            date_raw=self.date_var.get(),
            payment_method=self.payment_var.get(),
        )
        if errors or amount is None:
            messagebox.showerror(
                "Ошибка проверки данных",
                "\n".join(f"• {e}" for e in errors),
                parent=self.root,
            )
            return

        target = next(
            (e for e in self.expenses if e.expense_id == self.editing_expense_id),
            None,
        )
        if target is None:
            self._reset_form()
            return

        old_state = (
            target.title,
            target.amount,
            target.category,
            target.date,
            target.payment_method,
            target.note,
        )
        target.title = self.title_var.get().strip()
        target.amount = amount
        target.category = self.category_var.get()
        target.date = self.date_var.get().strip()
        target.payment_method = self.payment_var.get()
        target.note = self.note_var.get().strip()

        if not self._persist_all():
            (
                target.title,
                target.amount,
                target.category,
                target.date,
                target.payment_method,
                target.note,
            ) = old_state
            return

        self._reset_form()
        self._apply_filters()
        self._update_summary(warn_if_over=True)

    def _reset_form(self) -> None:
        self.editing_expense_id = None
        self.title_var.set("")
        self.amount_var.set("")
        self.category_var.set(EXPENSE_CATEGORIES[0])
        self.date_var.set(datetime.now().strftime(DATE_FORMAT))
        self.payment_var.set(PAYMENT_METHODS[0])
        self.note_var.set("")
        self.form_mode_var.set("Режим: добавление нового расхода")
        self.add_btn.configure(state=tk.NORMAL)
        self.save_edit_btn.configure(state=tk.DISABLED)

    def _delete_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning(
                "Запись не выбрана",
                "Выберите запись в таблице для удаления.",
                parent=self.root,
            )
            return

        exp = self.filtered_expenses[int(sel[0])]
        if not messagebox.askyesno(
            "Подтверждение удаления",
            f"Удалить расход №{exp.expense_id} «{exp.title}» ({_fmt_money(exp.amount)})?",
            parent=self.root,
        ):
            return

        if self.editing_expense_id == exp.expense_id:
            self._reset_form()

        self.expenses.remove(exp)
        if self._persist_all():
            self._apply_filters()
            self._update_summary(warn_if_over=False)

    # --- Бюджет, итоги, статистика и очистка ---

    def _set_budget(self) -> None:
        budget, err = parse_non_negative_amount(
            self.budget_input_var.get(), "Месячный бюджет"
        )
        if err or budget is None:
            messagebox.showerror("Ошибка бюджета", err or "Некорректный бюджет", parent=self.root)
            return

        old_budget = self.monthly_budget
        self.monthly_budget = budget
        if not self._persist_all():
            self.monthly_budget = old_budget
            return

        self._update_summary(warn_if_over=True)

    def _update_summary(self, *, warn_if_over: bool) -> None:
        stats = calculate_statistics(self.expenses, self.monthly_budget)
        self.stat_count_var.set(str(stats.count))
        self.stat_total_var.set(_fmt_money(stats.total_amount))
        self.stat_avg_var.set(_fmt_money(stats.average_amount))
        self.stat_max_var.set(
            f"{stats.max_expense.title} ({_fmt_money(stats.max_expense.amount)})"
            if stats.max_expense
            else "—"
        )
        self.stat_min_var.set(
            f"{stats.min_expense.title} ({_fmt_money(stats.min_expense.amount)})"
            if stats.min_expense
            else "—"
        )
        self.stat_budget_var.set(_fmt_money(stats.budget))
        self.stat_remaining_var.set(_fmt_money(stats.remaining))

        if stats.is_over_budget:
            self.remaining_label.configure(foreground="#b71c1c")
            if warn_if_over:
                messagebox.showwarning(
                    "Превышение бюджета",
                    f"Внимание! Расходы превысили установленный бюджет на {_fmt_money(abs(stats.remaining))}.",
                    parent=self.root,
                )
        else:
            self.remaining_label.configure(foreground="#1b5e20")

    def _open_category_stats(self) -> None:
        CategoryStatsWindow(self.root, self.expenses)

    def _clear_all_data(self) -> None:
        if not self.expenses and self.monthly_budget == 0:
            messagebox.showinfo(
                "Очистка данных", "Данные уже пусты.", parent=self.root
            )
            return

        if not messagebox.askyesno(
            "Подтверждение очистки",
            "Вы действительно хотите удалить все расходы и сбросить бюджет?",
            parent=self.root,
        ):
            return

        self.expenses.clear()
        self.monthly_budget = 0.0
        self.budget_input_var.set("0")
        self._reset_form()
        if self._persist_all():
            self._apply_filters()
            self._update_summary(warn_if_over=False)

    # --- Поиск, фильтрация и сортировка ---

    def _apply_filters(self) -> None:
        query = self.search_var.get().strip().lower()
        cat_f = self.filter_cat_var.get()
        pay_f = self.filter_pay_var.get()
        date_from = parse_date_strict(self.filter_date_from_var.get())
        date_to = parse_date_strict(self.filter_date_to_var.get())

        min_sum: float | None = None
        max_sum: float | None = None
        try:
            if self.filter_min_var.get().strip():
                min_sum = float(self.filter_min_var.get().strip().replace(",", "."))
        except ValueError:
            min_sum = None
        try:
            if self.filter_max_var.get().strip():
                max_sum = float(self.filter_max_var.get().strip().replace(",", "."))
        except ValueError:
            max_sum = None

        items: list[Expense] = []
        for exp in self.expenses:
            if query and query not in exp.title.lower():
                continue
            if cat_f != "Все категории" and exp.category != cat_f:
                continue
            if pay_f != "Все способы" and exp.payment_method != pay_f:
                continue
            exp_dt = parse_date_strict(exp.date)
            if date_from and (exp_dt is None or exp_dt < date_from):
                continue
            if date_to and (exp_dt is None or exp_dt > date_to):
                continue
            if min_sum is not None and exp.amount < min_sum:
                continue
            if max_sum is not None and exp.amount > max_sum:
                continue
            items.append(exp)

        reverse = self.sort_dir_var.get() == "По убыванию"
        sort_by = self.sort_by_var.get()
        if sort_by == "Название":
            items.sort(key=lambda e: e.title.lower(), reverse=reverse)
        elif sort_by == "Сумма":
            items.sort(key=lambda e: e.amount, reverse=reverse)
        elif sort_by == "Категория":
            items.sort(key=lambda e: e.category.lower(), reverse=reverse)
        else:
            items.sort(
                key=lambda e: (parse_date_strict(e.date) or datetime.min, e.expense_id),
                reverse=reverse,
            )

        self.filtered_expenses = items
        for iid in self.tree.get_children():
            self.tree.delete(iid)

        for idx, exp in enumerate(self.filtered_expenses):
            self.tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    exp.expense_id,
                    exp.title,
                    exp.category,
                    _fmt_money(exp.amount),
                    exp.date,
                    exp.payment_method,
                    exp.note,
                ),
            )

    def _reset_search(self) -> None:
        self.search_var.set("")
        self._apply_filters()

    def _show_all(self) -> None:
        self.search_var.set("")
        self.filter_cat_var.set("Все категории")
        self.filter_pay_var.set("Все способы")
        self.filter_date_from_var.set("")
        self.filter_date_to_var.set("")
        self.filter_min_var.set("")
        self.filter_max_var.set("")
        self.sort_by_var.set("Дата")
        self.sort_dir_var.set("По убыванию")
        self._apply_filters()
