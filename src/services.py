import json
import logging
import re
from typing import Any, Callable, Dict, List, TypeVar, cast

# Настройка логгера
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# TypeVar для сохранения сигнатуры декорируемой функции
F = TypeVar("F", bound=Callable[..., Any])


def log_decorator(func: F) -> F:
    """Декоратор для логирования вызова и завершения функции."""

    def wrapper(*args: Any, **kwargs: Any) -> Any:
        # Логируем аргументы (пропуская первый аргумент data/transactions для краткости)
        log_args = args[1:] if len(args) > 1 else args
        logger.info(f"Запуск функции: {func.__name__} с аргументами: {log_args} {kwargs}")

        result = func(*args, **kwargs)

        # Пытаемся посчитать количество найденных элементов, если результат - JSON-строка
        count = 0
        if isinstance(result, str):
            try:
                parsed = json.loads(result)
                if isinstance(parsed, list):
                    count = len(parsed)
                elif isinstance(parsed, dict):
                    count = len(parsed)
            except json.JSONDecodeError:
                pass

        logger.info(f"Функция {func.__name__} успешно завершена. Найдено/обработано записей: {count}")
        return result

    return cast(F, wrapper)


@log_decorator
def simple_search(transactions: List[Dict[str, Any]], query: str) -> str:
    """
    Простой поиск транзакций по категории и описанию.
    Приоритет: сначала проверяется совпадение в категории, затем в описании.
    Возвращает JSON-строку с найденными транзакциями.
    """
    if not query:
        return json.dumps([], ensure_ascii=False)

    query_lower = query.strip().lower()
    found_transactions: List[Dict[str, Any]] = []

    for tx in transactions:
        category = str(tx.get("Категория", "")).strip().lower()
        description = str(tx.get("Описание", "")).strip().lower()

        # Сначала ищем в категории, затем в описании
        if query_lower in category or query_lower in description:
            found_transactions.append(tx)

    return json.dumps(found_transactions, ensure_ascii=False)


@log_decorator
def search_by_mobile_phone(transactions: List[Dict[str, Any]]) -> str:
    """
    Поиск транзакций, содержащих мобильные номера телефонов в описании.
    Использует регулярное выражение для поиска номеров формата +7...
    Возвращает JSON-строку с найденными транзакциями.
    """
    # Регулярное выражение для мобильных номеров РФ
    # Поддерживает форматы: +7 921 11-22-33, +79955555555, +7 981 333 44 55 и т.д.
    phone_pattern = re.compile(r"\+7\s?\d{3}\s?\d{2,3}[\s-]?\d{2}[\s-]?\d{2}")
    found_transactions: List[Dict[str, Any]] = []

    for tx in transactions:
        description = str(tx.get("Описание", ""))
        if phone_pattern.search(description):
            found_transactions.append(tx)

    return json.dumps(found_transactions, ensure_ascii=False)


@log_decorator
def get_cashback_analysis(data: List[Dict[str, Any]], year: int, month: int) -> str:
    """
    Анализирует выгодность категорий повышенного кэшбэка за указанный месяц и год.
    Суммирует фактический кэшбэк по каждой категории.

    :param data: Список транзакций.
    :param year: Год анализа (например, 2021).
    :param month: Номер месяца (1-12).
    :return: JSON-строка вида {"Категория": сумма_кэшбэка}.
    """
    category_cashback: Dict[str, float] = {}

    for tx in data:
        # Извлекаем и валидируем дату
        date_str = str(tx.get("Дата операции", ""))
        if not date_str or date_str == "None":
            continue

        try:
            # Ожидаемый формат даты в файле: "ДД.ММ.ГГГГ ЧЧ:ММ:СС"
            date_part = date_str.split(" ")[0]
            day, m, y = date_part.split(".")

            # Проверяем, совпадают ли год и месяц с запрашиваемыми
            if int(y) == year and int(m) == month:
                category = str(tx.get("Категория", "")).strip()

                # Исключаем пустые категории и служебные операции
                if not category or category in {"Услуги банка", "Бонусы", "Переводы", "Пополнения", "None"}:
                    continue

                # Извлекаем сумму кэшбэка
                cashback_str = str(tx.get("Кэшбэк", "0")).replace(",", ".").strip()
                try:
                    cashback_amount = float(cashback_str)
                except ValueError:
                    cashback_amount = 0.0

                if cashback_amount > 0:
                    if category not in category_cashback:
                        category_cashback[category] = 0.0
                    category_cashback[category] += cashback_amount

        except ValueError:
            continue

    # Округляем значения до сотых для красоты
    result = {cat: round(amount, 2) for cat, amount in category_cashback.items()}

    # Сортируем по убыванию суммы кэшбэка (словари в Python 3.7+ сохраняют порядок)
    sorted_result = dict(sorted(result.items(), key=lambda item: item[1], reverse=True))

    return json.dumps(sorted_result, ensure_ascii=False)
