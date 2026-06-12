"""
Модульные тесты для утилитарных функций (src.utils).

Этот файл содержит набор тестов, написанных с использованием фреймворка pytest,
для проверки корректности работы функций обработки данных, работы с датами,
чтения файлов и взаимодействия с внешними API.

Основные проверяемые компоненты:
1. Работа с датами и временем:
   - get_greeting: Определение времени суток для приветствия (с fallback для невалидных дат).
   - get_start_of_month / get_end_of_month: Определение границ отчетного периода.

2. Загрузка и обработка транзакций:
   - load_transactions: Чтение Excel-файлов через pandas, обработка ошибок
     (FileNotFoundError, ImportError) и фильтрация пустых значений (None/NaN).
   - filter_by_date_range: Фильтрация транзакций по заданному диапазону дат.
   - process_operations: Агрегация трат по последним 4 цифрам карты, расчет общей
     суммы (только для транзакций со статусом "OK") и расчет кэшбэка (1%).
   - get_top_transactions: Сортировка и выбор топ-N транзакций по абсолютному
     значению суммы (по модулю).

3. Работа с настройками и внешними API (с использованием Mock):
   - get_user_settings: Чтение JSON-файла настроек через контекстный менеджер
     с корректной обработкой отсутствия файла (возврат None).
   - get_currency_rates: Запрос курсов валют, инвертирование полученного курса
     (1 / rate) и безопасная обработка ошибок API (возврат пустого списка).
   - get_stock_prices: Парсинг котировок акций (формат, совместимый с MOEX),
     обработка edge-case отсутствия необходимых колонок (например, "LAST").

Используемые инструменты:
- pytest: фреймворк для тестирования и параметризации (@pytest.mark.parametrize).
- unittest.mock (patch, MagicMock): изоляция внешних зависимостей (файловая система, сеть).
- pandas: создание мокированных DataFrame для тестирования загрузки данных.

Запуск тестов:
    pytest <имя_файла>.py -v
    pytest <имя_файла>.py --cov=src.utils  # с проверкой покрытия кода
"""

from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.utils import (filter_by_date_range, get_currency_rates, get_end_of_month, get_greeting, get_start_of_month,
                       get_stock_prices, get_top_transactions, get_user_settings, load_transactions,
                       process_operations)

# --- Фикстуры ---


@pytest.fixture
def sample_transactions() -> List[Dict[str, Any]]:
    """Фикстура с примером транзакций для тестирования логики фильтрации и агрегации."""
    return [
        {
            "Дата операции": "15.10.2023 14:30:00",
            "Статус": "OK",
            "Сумма операции": -1500.00,
            "Категория": "Супермаркеты",
            "Номер карты": "*1234",
            "Описание": "Магнит",
        },
        {
            "Дата операции": "20.10.2023 10:00:00",
            "Статус": "OK",
            "Сумма операции": -500.00,
            "Категория": "Кафе",
            "Номер карты": "*5678",
            "Описание": "Кофейня",
        },
        {
            "Дата операции": "05.11.2023 18:00:00",
            "Статус": "OK",
            "Сумма операции": -2000.00,
            "Категория": "Переводы",
            "Номер карты": "*1234",
            "Описание": "Перевод",
        },
        {
            "Дата операции": "10.10.2023 12:00:00",
            "Статус": "FAILED",
            "Сумма операции": -100.00,
            "Категория": "Супермаркеты",
            "Номер карты": "*1234",
            "Описание": "Ошибка",
        },
    ]


# --- Тесты для работы с датами и приветствиями ---


@pytest.mark.parametrize(
    "date_str, expected",
    [
        ("2023-10-10 08:00:00", "Доброе утро"),
        ("2023-10-10 14:00:00", "Добрый день"),
        ("2023-10-10 19:00:00", "Добрый вечер"),
        ("2023-10-10 23:00:00", "Доброй ночи"),
        ("2023-10-10 05:59:59", "Доброй ночи"),
        ("invalid-date", "Добрый день"),  # Проверка фоллбэка
    ],
)
def test_get_greeting(date_str: str, expected: str) -> None:
    assert get_greeting(date_str) == expected


@pytest.mark.parametrize(
    "date_str, expected_start, expected_end",
    [
        ("2021-11-23 12:07:47", "01.11.2021", "23.11.2021"),
        ("2023-01-05 00:00:00", "01.01.2023", "05.01.2023"),
    ],
)
def test_get_month_boundaries(date_str: str, expected_start: str, expected_end: str) -> None:
    assert get_start_of_month(date_str) == expected_start
    assert get_end_of_month(date_str) == expected_end


# --- Тесты для load_transactions (с Mock) ---


@patch("pandas.read_excel")
def test_load_transactions_success(mock_read_excel: MagicMock) -> None:
    df = pd.DataFrame({"col1": ["val1", None], "col2": ["val2", None]}, dtype=object)
    mock_read_excel.return_value = df

    result = load_transactions("dummy_path.xlsx")
    assert isinstance(result, list)
    assert len(result) == 1  # Вторая строка с None должна отфильтроваться
    assert result[0]["col1"] == "val1"
    mock_read_excel.assert_called_once_with("dummy_path.xlsx")


@patch("pandas.read_excel")
def test_load_transactions_file_not_found(mock_read_excel: MagicMock) -> None:
    mock_read_excel.side_effect = FileNotFoundError
    with pytest.raises(FileNotFoundError):
        load_transactions("non_existent.xlsx")


@patch("pandas.read_excel")
def test_load_transactions_import_error(mock_read_excel: MagicMock) -> None:
    mock_read_excel.side_effect = ImportError
    with pytest.raises(ImportError):
        load_transactions("dummy.xlsx")


# --- Тесты для фильтрации и агрегации ---


def test_filter_by_date_range(sample_transactions: List[Dict[str, Any]]) -> None:
    # Передаем дату в формате, который ожидает утилита
    date_to_filter = "2023-10-25 12:00:00"
    filtered = filter_by_date_range(sample_transactions, date_to_filter)

    # Транзакция от 10.10.2023 (даже со статусом FAILED) попадает в диапазон с 1 по 25 октября.
    assert len(filtered) == 3
    assert filtered[0]["Дата операции"] == "15.10.2023 14:30:00"
    assert filtered[1]["Дата операции"] == "20.10.2023 10:00:00"
    assert filtered[2]["Дата операции"] == "10.10.2023 12:00:00"


def test_process_operations(sample_transactions: List[Dict[str, Any]]) -> None:
    result = process_operations(sample_transactions)

    # Карта *1234: 1500.00 (ОК) + 2000.00
    # (Переводы - исключено, т.к. не "Супермаркеты"/"Кафе" или другая логика) = 1500.00
    # Карта *5678: 500.00 (ОК) = 500.00
    assert len(result) == 2

    assert result[0]["last_digits"] == "1234"
    assert result[0]["total_spent"] == 1500.00
    assert result[0]["cashback"] == 15.00

    assert result[1]["last_digits"] == "5678"
    assert result[1]["total_spent"] == 500.00
    assert result[1]["cashback"] == 5.00


def test_get_top_transactions(sample_transactions: List[Dict[str, Any]]) -> None:
    result = get_top_transactions(sample_transactions, top_n=2)

    # Абсолютные суммы: 2000.00, 1500.00, 500.00, 100.00
    assert len(result) == 2
    assert result[0]["amount"] == -2000.00
    assert result[1]["amount"] == -1500.00


# --- Тесты для работы с настройками и внешними API (с Mock) ---


@patch("json.load")
@patch("builtins.open")
def test_get_user_settings_success(mock_open_func: MagicMock, mock_json_load: MagicMock) -> None:
    mock_json_load.return_value = {"user_currencies": ["USD", "EUR"]}

    # Настраиваем MagicMock для поддержки контекстного менеджера (with open(...) as f:)
    mock_file_handle = MagicMock()
    mock_open_func.return_value.__enter__.return_value = mock_file_handle

    result = get_user_settings()
    assert result == {"user_currencies": ["USD", "EUR"]}
    mock_open_func.assert_called_once_with("user_settings.json", "r", encoding="utf-8")
    mock_json_load.assert_called_once_with(mock_file_handle)


@patch("builtins.open", side_effect=FileNotFoundError)
def test_get_user_settings_not_found(mock_open_func: MagicMock) -> None:
    result = get_user_settings()
    assert result is None


@patch("requests.get")
def test_get_currency_rates_success(mock_get: MagicMock) -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = {"rates": {"USD": 100.0, "EUR": 50.0}}
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    result = get_currency_rates(["USD", "EUR"])
    assert len(result) == 2
    assert result[0]["currency"] == "USD"
    assert result[0]["rate"] == 0.01  # 1 / 100.0
    assert result[1]["currency"] == "EUR"
    assert result[1]["rate"] == 0.02  # 1 / 50.0


@patch("requests.get")
def test_get_currency_rates_api_error(mock_get: MagicMock) -> None:
    mock_get.side_effect = Exception("API Error")
    result = get_currency_rates(["USD"])
    assert result == []


@patch("requests.get")
def test_get_stock_prices_success(mock_get: MagicMock) -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "marketdata": {"columns": ["SECID", "LAST", "OPEN"], "data": [["SBER", 250.50, 250.00]]}
    }
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    result = get_stock_prices(["SBER"])
    assert len(result) == 1
    assert result[0]["stock"] == "SBER"
    assert result[0]["price"] == 250.50


@patch("requests.get")
def test_get_stock_prices_no_data(mock_get: MagicMock) -> None:
    mock_response = MagicMock()
    # Симулируем ситуацию, когда биржа не вернула колонку LAST
    mock_response.json.return_value = {"marketdata": {"columns": ["SECID", "OPEN"], "data": [["SBER", 250.00]]}}
    mock_response.raise_for_status.return_value = None
    mock_get.return_value = mock_response

    result = get_stock_prices(["SBER"])
    assert result[0]["price"] is None
    assert "error" in result[0]
