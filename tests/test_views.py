import json
from unittest.mock import MagicMock, patch

import pytest

from src.views import main_page_jx, search_by_phone_view, search_transactions_view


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
    # Моки не требуются, так как функция возвращает ошибку до вызова зависимостей
    result_json = main_page_jx(invalid_date)
    result = json.loads(result_json)
    assert result["error"] == expected_error


@patch("src.views.simple_search")
@patch("src.views.load_transactions")
def test_search_transactions_view(mock_load_transactions: MagicMock, mock_simple_search: MagicMock) -> None:
    """Тестирование view для простого поиска."""
    mock_load_transactions.return_value = [{"test": "data"}]
    mock_simple_search.return_value = '{"result": "ok"}'

    result = search_transactions_view("query")
    assert result == '{"result": "ok"}'
    mock_load_transactions.assert_called_once_with("./data/operations.xlsx")
    mock_simple_search.assert_called_once_with([{"test": "data"}], "query")


@patch("src.views.search_by_mobile_phone")
@patch("src.views.load_transactions")
def test_search_by_phone_view(mock_load_transactions: MagicMock, mock_search_by_mobile_phone: MagicMock) -> None:
    """Тестирование view для поиска по мобильным номерам."""
    mock_load_transactions.return_value = [{"test": "data"}]
    mock_search_by_mobile_phone.return_value = '{"result": "ok"}'

    result = search_by_phone_view()
    assert result == '{"result": "ok"}'
    mock_load_transactions.assert_called_once_with("./data/operations.xlsx")
    mock_search_by_mobile_phone.assert_called_once_with([{"test": "data"}])
