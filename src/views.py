import json
import logging
from typing import Any, Dict, List, cast

import pandas as pd

from src.reports import spending_by_category, spending_by_weekday, spending_by_workday
from src.services import get_cashback_analysis, search_by_mobile_phone, simple_search
from src.utils import (
    filter_by_date_range,
    get_currency_rates,
    get_greeting,
    get_stock_prices,
    get_top_transactions,
    get_user_settings,
    load_transactions,
    process_operations,
)

logger = logging.getLogger(__name__)


def main_page_jx(dates: str) -> str:
    """Главная функция формирования JSON-страницы."""
    logger.info("Формирование главной страницы для даты: %s", dates)

    try:
        date_part = dates.split(" ")[0]
        year = int(date_part.split("-")[0])
        if year < 2018:
            return json.dumps({"error": "Данные доступны только с 2018 года"}, ensure_ascii=False)
        elif year > 2021:
            return json.dumps({"error": "Данные доступны только до 2021 года"}, ensure_ascii=False)
    except Exception as e:
        logger.error("Ошибка парсинга входной даты: %s", e)
        return json.dumps({"error": "Неверный формат даты. Ожидается YYYY-MM-DD HH:MM:SS"}, ensure_ascii=False)

    data_list = load_transactions("./data/operations.xlsx")

    settings = get_user_settings()
    if not settings:
        settings = {"user_currencies": [], "user_stocks": []}

    currencies: List[str] = settings.get("user_currencies", [])
    stocks: List[str] = settings.get("user_stocks", [])

    filter_list = filter_by_date_range(data_list, dates)

    to_json: Dict[str, Any] = {
        "greeting": get_greeting(dates),
        "cards": process_operations(filter_list),
        "top_transactions": get_top_transactions(filter_list),
        "currency_rates": get_currency_rates(currencies, base_currency="RUB"),
        "stock_prices": get_stock_prices(stocks),
    }

    return json.dumps(to_json, ensure_ascii=False)


def search_transactions_view(query: str) -> str:
    """простой поиск по таблице."""
    data_list: List[Dict[str, Any]] = load_transactions("./data/operations.xlsx")
    return simple_search(data_list, query)


def search_by_phone_view() -> str:
    """поиск транзакций по мобильным номерам."""
    data_list: List[Dict[str, Any]] = load_transactions("./data/operations.xlsx")
    return search_by_mobile_phone(data_list)


def cashback_analysis_view(year: int, month: int) -> str:
    """анализа кэшбэка за месяц."""
    data_list: List[Dict[str, Any]] = load_transactions("./data/operations.xlsx")
    return get_cashback_analysis(data_list, year, month)


def spending_by_category_view(category: str, date: str) -> str:
    """анализ полученных трат по категории за 3 месяца."""
    data_list = load_transactions("./data/operations.xlsx")
    df = pd.DataFrame(data_list)
    result_df = spending_by_category(df, category, date)
    return cast(str, result_df.to_json(orient="records", force_ascii=False, indent=4))


def spending_by_weekday_view(date: str) -> str:
    """средний анализ полученных трат по дням недели."""
    data_list = load_transactions("./data/operations.xlsx")
    df = pd.DataFrame(data_list)
    result_df = spending_by_weekday(df, date)
    return cast(str, result_df.to_json(orient="records", force_ascii=False, indent=4))


def spending_by_workday_view(date: str) -> str:
    """средних анализ полученных трат рабочий/выходной."""
    data_list = load_transactions("./data/operations.xlsx")
    df = pd.DataFrame(data_list)
    result_df = spending_by_workday(df, date)
    return cast(str, result_df.to_json(orient="records", force_ascii=False, indent=4))
