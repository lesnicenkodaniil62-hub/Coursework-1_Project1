import json
from typing import Any, Callable, Tuple
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.views import (
    cashback_analysis_view,
    main_page_jx,
    search_by_phone_view,
    search_transactions_view,
    spending_by_category_view,
    spending_by_weekday_view,
    spending_by_workday_view,
)


@patch("src.views.get_stock_prices")
@patch("src.views.get_currency_rates")
@patch("src.views.get_top_transactions")
@patch("src.views.process_operations")
@patch("src.views.filter_by_date_range")
@patch("src.views.get_user_settings")
@patch("src.views.load_transactions")
@patch("src.views.get_greeting")
def test_main_page_jx_success(
    mock_get_greeting: MagicMock,
    mock_load_transactions: MagicMock,
    mock_get_user_settings: MagicMock,
    mock_filter_by_date_range: MagicMock,
    mock_process_operations: MagicMock,
    mock_get_top_transactions: MagicMock,
    mock_get_currency_rates: MagicMock,
    mock_get_stock_prices: MagicMock,
) -> None:
    """Тестирование успешного формирования главной страницы."""
    mock_get_greeting.return_value = "Привет"
    mock_load_transactions.return_value = []
    mock_get_user_settings.return_value = {"user_currencies": ["USD"], "user_stocks": ["AAPL"]}
    mock_filter_by_date_range.return_value = []
    mock_process_operations.return_value = []
    mock_get_top_transactions.return_value = []
    mock_get_currency_rates.return_value = {"USD": 75.0}
    mock_get_stock_prices.return_value = {"AAPL": 150.0}

    result_json = main_page_jx("2021-01-01 10:00:00")
    result = json.loads(result_json)

    assert result["greeting"] == "Привет"
    assert result["currency_rates"] == {"USD": 75.0}
    assert result["stock_prices"] == {"AAPL": 150.0}
    mock_load_transactions.assert_called_once_with("./data/operations.xlsx")


@pytest.mark.parametrize(
    "invalid_date, expected_error",
    [
        ("2017-01-01 10:00:00", "Данные доступны только с 2018 года"),
        ("2022-01-01 10:00:00", "Данные доступны только до 2021 года"),
        ("invalid-date", "Неверный формат даты. Ожидается YYYY-MM-DD HH:MM:SS"),
    ],
)
def test_main_page_jx_invalid_dates(invalid_date: str, expected_error: str) -> None:
    """Тестирование обработки некорректных дат в main_page_jx."""
    result_json = main_page_jx(invalid_date)
    result = json.loads(result_json)
    assert result["error"] == expected_error


@patch("src.views.simple_search")
@patch("src.views.load_transactions")
def test_search_transactions_view(mock_load_transactions: MagicMock, mock_simple_search: MagicMock) -> None:
    """Тестирование простой поиск."""
    mock_load_transactions.return_value = [{"test": "data"}]
    mock_simple_search.return_value = '{"result": "ok"}'

    result = search_transactions_view("query")
    assert result == '{"result": "ok"}'
    mock_load_transactions.assert_called_once_with("./data/operations.xlsx")
    mock_simple_search.assert_called_once_with([{"test": "data"}], "query")


@patch("src.views.search_by_mobile_phone")
@patch("src.views.load_transactions")
def test_search_by_phone_view(mock_load_transactions: MagicMock, mock_search_by_mobile_phone: MagicMock) -> None:
    """Тестирование поиск транзакций по мобильным номерам."""
    mock_load_transactions.return_value = [{"test": "data"}]
    mock_search_by_mobile_phone.return_value = '{"result": "ok"}'

    result = search_by_phone_view()
    assert result == '{"result": "ok"}'
    mock_load_transactions.assert_called_once_with("./data/operations.xlsx")
    mock_search_by_mobile_phone.assert_called_once_with([{"test": "data"}])


@patch("src.views.get_cashback_analysis")
@patch("src.views.load_transactions")
def test_cashback_analysis_view(mock_load_transactions: MagicMock, mock_get_cashback_analysis: MagicMock) -> None:
    """Тестирование анализа кэшбэка."""
    mock_load_transactions.return_value = [{"test": "data"}]
    mock_get_cashback_analysis.return_value = '{"Еда": 100.0}'

    result = cashback_analysis_view(2021, 1)
    assert result == '{"Еда": 100.0}'
    mock_load_transactions.assert_called_once_with("./data/operations.xlsx")
    mock_get_cashback_analysis.assert_called_once_with([{"test": "data"}], 2021, 1)


@pytest.mark.parametrize(
    "view_func, report_func_name, args",
    [
        (spending_by_category_view, "spending_by_category", ("Еда", "2021-01-01 12:00:00")),
        (spending_by_weekday_view, "spending_by_weekday", ("2021-01-01 12:00:00",)),
        (spending_by_workday_view, "spending_by_workday", (None,)),
    ],
)
def test_spending_views(
    view_func: Callable[..., str],
    report_func_name: str,
    args: Tuple[Any, ...],
) -> None:
    """Параметризованный тест для функций трат."""
    with patch("src.views.load_transactions") as mock_load, patch(f"src.views.{report_func_name}") as mock_report:
        mock_load.return_value = [{"test": "data"}]
        # Возвращаем реальный DataFrame, чтобы метод .to_json() отработал корректно
        mock_report.return_value = pd.DataFrame({"col1": ["val1"], "col2": [100.0]})

        result = view_func(*args)
        parsed = json.loads(result)
        assert parsed == [{"col1": "val1", "col2": 100.0}]

        mock_load.assert_called_once_with("./data/operations.xlsx")
        mock_report.assert_called_once()

        # Проверяем, что в отчет была передана корректная DataFrame и аргументы
        call_args = mock_report.call_args[0]
        assert isinstance(call_args[0], pd.DataFrame)
        for i, arg in enumerate(args):
            assert call_args[i + 1] == arg
