import json
from typing import Any, Dict, List

import pytest

from src.services import search_by_mobile_phone, simple_search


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
