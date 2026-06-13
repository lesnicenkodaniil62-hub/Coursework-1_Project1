import json
import os
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import pytest

from src.reports import save_report, spending_by_category, spending_by_weekday, spending_by_workday


@pytest.fixture
def sample_transactions() -> pd.DataFrame:
    """
    Фикстура для создания тестового DataFrame с транзакциями.

    :return: DataFrame с тестовыми данными.
    """
    data: Dict[str, List[Any]] = {
        "Дата операции": [
            "01.11.2021 10:00:00",
            "01.11.2021 12:00:00",
            "06.11.2021 10:00:00",
            "07.11.2021 10:00:00",
            "01.12.2021 10:00:00",
            "15.11.2021 10:00:00",
        ],
        "Категория": ["Супермаркеты", "Супермаркеты", "Рестораны", "Рестораны", "Супермаркеты", "Супермаркеты"],
        "Сумма операции": [-100.0, -200.0, -50.0, -150.0, -300.0, -150.0],
        "Статус": ["OK", "OK", "OK", "OK", "OK", "OK"],
    }
    return pd.DataFrame(data)


def test_spending_by_category(sample_transactions: pd.DataFrame) -> None:
    """
    Тестирование функции spending_by_category.
    Проверяет корректность группировки трат по месяцам для заданной категории.

    :param sample_transactions: Тестовый DataFrame.
    """
    result: pd.DataFrame = spending_by_category(sample_transactions, "Супермаркеты", "2021-12-01")

    assert not result.empty, "Результат не должен быть пустым"
    assert "Месяц" in result.columns, "Должна быть колонка 'Месяц'"
    assert "Сумма трат" in result.columns, "Должна быть колонка 'Сумма трат'"

    december_data = result[result["Месяц"] == "2021-12"]
    assert not december_data.empty, "Данные за декабрь должны присутствовать"
    assert december_data["Сумма трат"].values[0] == 300.0, "Сумма трат за декабрь должна быть 300.0"


def test_spending_by_weekday(sample_transactions: pd.DataFrame) -> None:
    """
    Тестирование функции spending_by_weekday.
    Проверяет корректность расчета средних трат по дням недели.

    :param sample_transactions: Тестовый DataFrame.
    """
    result: pd.DataFrame = spending_by_weekday(sample_transactions, "2021-12-01")

    assert not result.empty, "Результат не должен быть пустым"
    assert "День недели" in result.columns, "Должна быть колонка 'День недели'"
    assert "Средние траты" in result.columns, "Должна быть колонка 'Средние траты'"

    assert "Понедельник" in result["День недели"].values, "Должен быть Понедельник"


def test_spending_by_workday(sample_transactions: pd.DataFrame) -> None:
    """
    Тестирование функции spending_by_workday.
    Проверяет корректность расчета средних трат по типам дней (рабочий/выходной).

    :param sample_transactions: Тестовый DataFrame.
    """
    result: pd.DataFrame = spending_by_workday(sample_transactions, "2021-12-01")

    assert not result.empty, "Результат не должен быть пустым"
    assert "Тип дня" in result.columns, "Должна быть колонка 'Тип дня'"
    assert "Средние траты" in result.columns, "Должна быть колонка 'Средние траты'"

    assert "Рабочий" in result["Тип дня"].values or "Выходной" in result["Тип дня"].values


def test_save_report_decorator_with_filename(sample_transactions: pd.DataFrame, tmp_path: Path) -> None:
    """
    Тестирование декоратора save_report с явным указанием имени файла.

    :param sample_transactions: Тестовый DataFrame.
    :param tmp_path: Временная директория pytest.
    """
    filename: str = str(tmp_path / "test_report.json")

    @save_report(filename)
    def dummy_report(df: pd.DataFrame) -> pd.DataFrame:
        return df.groupby("Категория")["Сумма операции"].sum().reset_index()

    dummy_report(sample_transactions)

    assert os.path.exists(filename), "Файл отчета должен быть создан"

    with open(filename, "r", encoding="utf-8") as f:
        data: List[Dict[str, Any]] = json.load(f)

    assert isinstance(data, list), "Данные в JSON должны быть списком"
    assert len(data) > 0, "Список данных не должен быть пустым"


def test_save_report_decorator_without_filename(sample_transactions: pd.DataFrame) -> None:
    """
    Тестирование декоратора save_report без указания имени файла (автогенерация).

    :param sample_transactions: Тестовый DataFrame.
    """

    @save_report
    def dummy_report_auto(df: pd.DataFrame) -> pd.DataFrame:
        return df.groupby("Категория")["Сумма операции"].sum().reset_index()

    # Вызываем функцию напрямую, так как возвращаемое значение в тесте не используется
    dummy_report_auto(sample_transactions)

    files = [f for f in os.listdir(".") if f.startswith("report_dummy_report_auto_") and f.endswith(".json")]
    assert len(files) > 0, "Файл отчета с автогенерируемым именем должен быть создан"

    # Удаляем тестовые файлы после проверки
    for f in files:
        os.remove(f)
