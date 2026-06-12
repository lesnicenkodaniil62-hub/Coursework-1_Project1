import json
import os
import sys

# Гарантируем, что корень проекта добавлен в sys.path для корректного импорта папки src
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.views import cashback_analysis_view, main_page_jx, search_by_phone_view, search_transactions_view


def pretty_print_json(json_str: str) -> None:
    """Форматирует и выводит JSON-строку в читаемом виде."""
    try:
        parsed = json.loads(json_str)
        print(json.dumps(parsed, ensure_ascii=False, indent=4))
    except (json.JSONDecodeError, TypeError):
        print(json_str)


if __name__ == "__main__":
    while True:
        print("\n" + "=" * 50)
        print("МЕНЮ АНАЛИТИКИ БАНКОВСКИХ ОПЕРАЦИЙ")
        print("=" * 50)
        print("1.Главная страница (сводка за месяц)")
        print("2.Поиск по категории или описанию")
        print("3.Поиск транзакций по номерам телефонов")
        print("4.Анализ кэшбэка за период")
        print("0.Выход")
        print("=" * 50)

        choice = input("Выберите действие (0-4): ").strip()

        if choice == "1":
            date_input = input("Введите дату (формат YYYY-MM-DD или YYYY-MM-DD HH:MM:SS): ").strip()
            # Если введена только дата, добавляем время для корректной работы приветствия
            if len(date_input) == 10:
                date_input += " 12:00:00"
            print("\nФормирование отчета...")
            pretty_print_json(main_page_jx(date_input))

        elif choice == "2":
            query = input("Введите слово для поиска: ").strip()
            if query:
                print("\nВыполняется поиск...")
                pretty_print_json(search_transactions_view(query))
            else:
                print("Запрос не может быть пустым.")

        elif choice == "3":
            print("\nПоиск транзакций с номерами телефонов...")
            pretty_print_json(search_by_phone_view())

        elif choice == "4":
            try:
                year = int(input("Введите год (например, 2019): "))
                month = int(input("Введите месяц (1-12): "))
                print("\nАнализ кэшбэка...")
                pretty_print_json(cashback_analysis_view(year, month))
            except ValueError:
                print("Ошибка: Год и месяц должны быть целыми числами!")

        elif choice == "0":
            print("До свидания!")
            break

        else:
            print("Неверный ввод. Выберите пункт из меню.")