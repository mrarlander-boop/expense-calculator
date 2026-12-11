"""Точка входа в приложение «Калькулятор расходов»."""

import tkinter as tk

from app import ExpenseCalculatorApp


def main() -> None:
    root = tk.Tk()
    ExpenseCalculatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
