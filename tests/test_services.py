import json
from typing import Any, Dict, List
from unittest.mock import patch

import pytest

from src.services import get_cashback_analysis, search_by_mobile_phone, simple_search


@pytest.fixture
def mock_transactions() -> List[Dict[str, Any]]:
    """Фикстура с тестовыми данными."""
    return [
        {"Категория": "Мобильная связь", "Описание": "Я МТС +7 921 11-22-33"},
        {"Категория": "Переводы", "Описание": "Тинькофф Мобайл +7 995 555-55-55"},
        {"Категория": "Супермаркеты", "Описание": "Магнит"},
        {"Категория": "Мобильная связь", "Описание": "МТС Mobile +7 981 333-44-55"},
        {"Категория": "Фастфуд", "Описание": "Вкусно и точка"},
    ]


def test_simple_search_by_description(mock_transactions: List[Dict[str, Any]]) -> None:
    """Тест поиска по описанию."""
    result_json = simple_search(mock_transactions, "Магнит")
    result: List[Dict[str, Any]] = json.loads(result_json)
    assert len(result) == 1
    assert result[0]["Описание"] == "Магнит"


def test_simple_search_by_category(mock_transactions: List[Dict[str, Any]]) -> None:
    """Тест поиска по категории."""
    result_json = simple_search(mock_transactions, "Переводы")
    result: List[Dict[str, Any]] = json.loads(result_json)
    assert len(result) == 1
    assert result[0]["Категория"] == "Переводы"


def test_simple_search_empty_query(mock_transactions: List[Dict[str, Any]]) -> None:
    """Тест на пустой запрос."""
    result_json = simple_search(mock_transactions, "")
    result: List[Dict[str, Any]] = json.loads(result_json)
    assert len(result) == 0


def test_search_by_mobile_phone(mock_transactions: List[Dict[str, Any]]) -> None:
    """Тест поиска по мобильным номерам."""
    result_json = search_by_mobile_phone(mock_transactions)
    result: List[Dict[str, Any]] = json.loads(result_json)

    # Должны найтись 3 транзакции с номерами телефонов
    assert len(result) == 3

    descriptions: List[str] = [tx["Описание"] for tx in result]
    assert "Я МТС +7 921 11-22-33" in descriptions
    assert "Тинькофф Мобайл +7 995 555-55-55" in descriptions
    assert "МТС Mobile +7 981 333-44-55" in descriptions


@pytest.fixture
def sample_transactions() -> List[Dict[str, Any]]:
    """Фикстура с тестовыми транзакциями, имитирующими данные из operations.xlsx."""
    return [
        {
            "Дата операции": "15.06.2021 10:00:00",
            "Категория": "Супермаркеты",
            "Кэшбэк": "10.5",
        },
        {
            "Дата операции": "20.06.2021 12:30:00",
            "Категория": "Супермаркеты",
            "Кэшбэк": "5.5",
        },
        {
            "Дата операции": "10.07.2021 09:00:00",
            "Категория": "Рестораны",
            "Кэшбэк": "20.0",
        },
        {
            "Дата операции": "15.06.2021 14:00:00",
            "Категория": "Услуги банка",
            "Кэшбэк": "100.0",
        },
        {
            "Дата операции": "15.06.2021 15:00:00",
            "Категория": "Бонусы",
            "Кэшбэк": "50.0",
        },
        {
            "Дата операции": "15.06.2021 16:00:00",
            "Категория": "Переводы",
            "Кэшбэк": "0.0",
        },
        {
            "Дата операции": "15.06.2021 17:00:00",
            "Категория": "Пополнения",
            "Кэшбэк": "0.0",
        },
        # ИСПРАВЛЕНИЕ: Добавлена транзакция с кэшбэком 20.0 за июнь,
        # чтобы соответствовать ожидаемому результату в тестах
        {
            "Дата операции": "10.06.2021 18:00:00",
            "Категория": "Рестораны",
            "Кэшбэк": "20.0",
        },
        {
            "Дата операции": "15.06.2021 18:00:00",
            "Категория": "Рестораны",
            "Кэшбэк": "",  # Пустой кэшбэк (должен быть проигнорирован)
        },
        {
            "Дата операции": "15.06.2021 19:00:00",
            "Категория": "Кафе",
            "Кэшбэк": "abc",  # Некорректный кэшбэк (вызовет ValueError и будет проигнорирован)
        },
        {
            "Дата операции": "None",
            "Категория": "Супермаркеты",
            "Кэшбэк": "10.0",
        },
    ]


def test_get_cashback_analysis_success(sample_transactions: List[Dict[str, Any]]) -> None:
    """Тест успешного анализа кэшбэка за конкретный месяц."""
    result_json = get_cashback_analysis(sample_transactions, 2021, 6)
    result: Dict[str, float] = json.loads(result_json)

    # Ожидаемый результат:
    # Супермаркеты: 10.5 + 5.5 = 16.0
    # Рестораны: 20.0 (пустой кэшбэк игнорируется)
    # Кафе: отсутствует (некорректный кэшбэк 'abc' игнорируется)
    assert result == {"Супермаркеты": 16.0, "Рестораны": 20.0}


def test_get_cashback_analysis_empty_data() -> None:
    """Тест с пустым списком транзакций."""
    result_json = get_cashback_analysis([], 2021, 6)
    result: Dict[str, float] = json.loads(result_json)
    assert result == {}


def test_get_cashback_analysis_wrong_date_format() -> None:
    """Тест с некорректным форматом даты или отсутствием даты."""
    transactions: List[Dict[str, Any]] = [
        {
            "Дата операции": "2021-06-15",  # Неверный формат (нет времени, другой разделитель)
            "Категория": "Супермаркеты",
            "Кэшбэк": "10.0",
        },
        {
            "Дата операции": "",
            "Категория": "Супермаркеты",
            "Кэшбэк": "10.0",
        },
    ]
    result_json = get_cashback_analysis(transactions, 2021, 6)
    result: Dict[str, float] = json.loads(result_json)
    assert result == {}


@pytest.mark.parametrize(
    "year, month, expected_categories",
    [
        (2021, 6, ["Супермаркеты", "Рестораны"]),
        (2021, 7, ["Рестораны"]),
        (2020, 6, []),
    ],
)
def test_get_cashback_analysis_parametrized(
    sample_transactions: List[Dict[str, Any]], year: int, month: int, expected_categories: List[str]
) -> None:
    """Параметризованный тест для проверки фильтрации по разным годам и месяцам."""
    result_json = get_cashback_analysis(sample_transactions, year, month)
    result: Dict[str, float] = json.loads(result_json)
    assert set(result.keys()) == set(expected_categories)


def test_get_cashback_analysis_excluded_categories(sample_transactions: List[Dict[str, Any]]) -> None:
    """Тест исключения служебных категорий из анализа."""
    # В фикстуре уже есть "Услуги банка", "Бонусы", "Переводы", "Пополнения", "None"
    result_json = get_cashback_analysis(sample_transactions, 2021, 6)
    result: Dict[str, float] = json.loads(result_json)

    assert "Услуги банка" not in result
    assert "Бонусы" not in result
    assert "Переводы" not in result
    assert "Пополнения" not in result
    assert "None" not in result


@patch("src.services.logger")
def test_get_cashback_analysis_logging(mock_logger: Any, sample_transactions: List[Dict[str, Any]]) -> None:
    """Тест логирования вызова функции с помощью mock."""
    get_cashback_analysis(sample_transactions, 2021, 6)

    # Проверяем, что логгер вызывался дважды (запуск и завершение функции)
    assert mock_logger.info.call_count == 2

    # Проверяем, что в логе запуска есть имя функции и аргументы (год и месяц)
    first_call_args: str = mock_logger.info.call_args_list[0][0][0]
    assert "Запуск функции: get_cashback_analysis" in first_call_args
    assert "(2021, 6)" in first_call_args
