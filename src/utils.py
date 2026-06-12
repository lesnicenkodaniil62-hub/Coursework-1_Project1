import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

FilePath = Union[str, Path]


def get_greeting(date_str: str) -> str:
    """Возвращает приветствие в зависимости от часа."""
    logger.info("Получение приветствия для даты: %s", date_str)
    try:
        # Безопасно парсим формат YYYY-MM-DD HH:MM:SS
        dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
        hour = dt.hour
    except ValueError:
        # Фоллбэк, если время не было передано
        hour = 12

    if 6 <= hour <= 11:
        return "Доброе утро"
    if 12 <= hour <= 17:
        return "Добрый день"
    if 18 <= hour <= 22:
        return "Добрый вечер"
    return "Доброй ночи"


def get_start_of_month(date_str: str) -> str:
    """
    Принимает дату YYYY-MM-DD HH:MM:SS и возвращает первое число этого месяца.
    Пример: "2021-11-23 12:07:47" -> "01.11.2021"
    """
    logger.debug("Получение начала месяца для даты: %s", date_str)
    date_part = date_str.split(" ")[0]
    dt = datetime.strptime(date_part, "%Y-%m-%d")
    return f"01.{dt.month:02d}.{dt.year}"


def get_end_of_month(date_str: str) -> str:
    """
    Принимает дату YYYY-MM-DD HH:MM:SS и возвращает нужный формат даты.
    Пример: "2021-11-23 12:07:47" -> "23.11.2021"
    """
    logger.debug("Получение нужный формат даты: %s", date_str)
    # Извлекаем часть с датой (до буквы T)
    date_part = date_str.split(" ")[0]

    # Разделяем на год, месяц, день
    year, month, day = date_part.split("-")

    # Возвращаем в формате ДД.ММ.ГГГГ
    return f"{day}.{month}.{year}"


def load_transactions(file_path: FilePath) -> List[Dict[str, Any]]:
    """Считывает финансовые операции из Excel-файла."""
    logger.info("Загрузка транзакций из файла: %s", file_path)
    try:
        df = pd.read_excel(file_path)
    except ImportError as exc:
        logger.error("Отсутствует пакет openpyxl для чтения xlsx")
        raise ImportError("Установите пакет: pip install openpyxl") from exc
    except FileNotFoundError as exc:
        logger.error("Файл не найден: %s", file_path)
        raise FileNotFoundError(f"Файл не найден: {file_path}") from exc
    except Exception as exc:
        logger.error("Ошибка при чтении файла %s: %s", file_path, exc)
        raise RuntimeError(f"Ошибка при чтении файла {file_path}: {exc}") from exc

    df_clean = df.where(df.notna(), None)
    records: List[Dict[str, Any]] = df_clean.to_dict(orient="records")
    result: List[Dict[str, Any]] = [row for row in records if any(v is not None for v in row.values())]
    logger.info("Загружено транзакций: %d", len(result))
    return result


def filter_by_date_range(
    data_list: List[Dict[str, Any]],
    date: str,
) -> List[Dict[str, Any]]:
    """Фильтрует список словарей по диапазону дат (в пределах месяца)."""
    logger.info("Фильтрация транзакций по дате: %s", date)
    start_dt: str = get_start_of_month(date)
    end_dt: str = get_end_of_month(date)  # Используем корректный конец месяца
    date_format: str = "%d.%m.%Y"  # Формат таблицы DD.MM.YYYY

    start_d: datetime = datetime.strptime(start_dt, date_format)
    end_d: datetime = datetime.strptime(end_dt, date_format)

    filtered_list: List[Dict[str, Any]] = []
    for item in data_list:
        date_str: Optional[str] = item.get("Дата операции")
        if not date_str:
            continue
        try:
            item_dt: str = str(date_str).split(" ")[0]
            item_d: datetime = datetime.strptime(item_dt, date_format)
            if start_d <= item_d <= end_d:
                filtered_list.append(item)
        except ValueError:
            continue

    logger.info("Отфильтровано транзакций: %d", len(filtered_list))
    return filtered_list


def process_operations(operations_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Агрегирует расходы по картам и считает кэшбэк 1%."""
    logger.info("Обработка операций, всего: %d", len(operations_list))
    excluded_categories = {"Услуги банка", "Бонусы", "Переводы", "Пополнения", "", " ", None}
    card_stats: Dict[str, float] = {}

    for op in operations_list:
        category: str = str(op.get("Категория", "")).strip()
        status: str = str(op.get("Статус", "")).strip()
        card: str = str(op.get("Номер карты", "")).strip()

        if status != "OK" or category in excluded_categories:
            continue
        if not card or card == "nan":
            continue

        try:
            amount_str: str = str(op.get("Сумма операции", "0")).replace(",", ".")
            amount: float = abs(float(amount_str))
        except (ValueError, TypeError):
            continue

        last_digits: str = card.replace("*", "").strip()
        card_stats[last_digits] = card_stats.get(last_digits, 0.0) + amount

    result_cards: List[Dict[str, Any]] = []
    for last_digits, total_spent in card_stats.items():
        total_spent = round(total_spent, 2)
        cashback: float = round(total_spent * 0.01, 2)
        result_cards.append(
            {
                "last_digits": last_digits,
                "total_spent": total_spent,
                "cashback": cashback,
            }
        )

    result_cards.sort(key=lambda x: x["total_spent"], reverse=True)
    logger.info("Сформировано карточных групп: %d", len(result_cards))
    return result_cards


def get_top_transactions(operations_list: List[Dict[str, Any]], top_n: int = 5) -> List[Dict[str, Any]]:
    """Возвращает top_n транзакций по абсолютной сумме."""
    logger.info("Получение топ-%d транзакций", top_n)
    transactions: List[Dict[str, Any]] = []

    for row in operations_list:
        raw_date: str = str(row.get("Дата операции", "")).strip()
        date: str = raw_date.split(" ")[0] if raw_date else ""
        try:
            amount_str: str = str(row.get("Сумма операции", "0")).replace(",", ".").strip()
            amount: float = float(amount_str)
        except ValueError:
            amount = 0.0

        transactions.append(
            {
                "date": date,
                "amount": amount,
                "category": str(row.get("Категория", "")).strip(),
                "description": str(row.get("Описание", "")).strip(),
                "_abs_amount": abs(amount),
            }
        )

    transactions.sort(key=lambda x: x["_abs_amount"], reverse=True)
    result: List[Dict[str, Any]] = []
    for t in transactions[:top_n]:
        result.append(
            {
                "date": t["date"],
                "amount": t["amount"],
                "category": t["category"],
                "description": t["description"],
            }
        )
    logger.info("Топ транзакций сформирован, количество: %d", len(result))
    return result


def get_user_settings() -> Optional[Dict[str, Any]]:
    """Загружает пользовательские настройки из user_settings.json."""
    logger.info("Загрузка пользовательских настроек")
    filename: str = "user_settings.json"
    try:
        with open(filename, "r", encoding="utf-8") as f:
            data_json: Dict[str, Any] = json.load(f)
        logger.info("Настройки успешно загружены")
        return data_json
    except FileNotFoundError:
        logger.error("Файл %s не найден.", filename)
        return None


def get_currency_rates(currencies: List[str], base_currency: str = "RUB") -> List[Dict[str, Any]]:
    """Получает курсы валют через open.er-api.com."""
    logger.info("Получение курсов валют: %s (база: %s)", currencies, base_currency)
    url: str = f"https://open.er-api.com/v6/latest/{base_currency}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data: Dict[str, Any] = response.json()
        rates: Dict[str, float] = data["rates"]

        result: List[Dict[str, Any]] = []
        for curr in currencies:
            if curr in rates:
                rate: float = 1 / rates[curr]
                result.append({"currency": curr, "rate": round(rate, 2)})
            else:
                result.append({"currency": curr, "rate": None, "error": "Валюта не найдена"})
        logger.info("Курсы валют получены")
        return result
    except Exception as e:
        logger.error("Ошибка при получении курсов валют: %s", e)
        return []


def get_stock_prices(stocks: List[str]) -> List[Dict[str, Any]]:
    """Получает текущие цены акций с Московской биржи."""
    logger.info("Получение цен акций: %s", stocks)
    result: List[Dict[str, Any]] = []

    for stock in stocks:
        try:
            url: str = f"https://iss.moex.com/iss/engines/stock/markets/shares/boards/TQBR/securities/{stock}.json"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data: Dict[str, Any] = response.json()

            market_data: List[List[Any]] = data.get("marketdata", {}).get("data", [])
            if market_data and len(market_data[0]) > 0:
                columns: List[str] = data["marketdata"]["columns"]
                if "LAST" in columns:
                    last_idx: int = columns.index("LAST")
                    last_price: Any = market_data[0][last_idx]
                    if last_price is not None:
                        result.append({"stock": stock, "price": round(float(last_price), 2)})
                    else:
                        result.append({"stock": stock, "price": None, "error": "Торги не идут"})
                else:
                    result.append({"stock": stock, "price": None, "error": "Нет данных LAST"})
            else:
                result.append({"stock": stock, "price": None, "error": "Тикер не найден"})
        except Exception as e:
            logger.error("Ошибка при получении цены %s: %s", stock, e)
            result.append({"stock": stock, "price": None, "error": str(e)})

    logger.info("Цены акций получены")
    return result
