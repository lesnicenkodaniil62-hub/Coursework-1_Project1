import calendar
import functools
import json
import logging
import os
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Union, cast, overload

import pandas as pd

logger = logging.getLogger(__name__)

# Тип для функции отчета
ReportFunc = Callable[..., pd.DataFrame]


@overload
def save_report(func: ReportFunc) -> ReportFunc:
    ...


@overload
def save_report(filename: str) -> Callable[[ReportFunc], ReportFunc]:
    ...


def save_report(  # type: ignore[misc]
    func_or_filename: Union[ReportFunc, str, None] = None,
) -> Union[ReportFunc, Callable[[ReportFunc], ReportFunc]]:
    """
    Декоратор для сохранения результата отчета в JSON-файл.
    Поддерживает вызов как с параметром (имя файла), так и без него.

    :param func_or_filename: Имя файла для сохранения или декорируемая функция.
    :return: Декоратор или декорированная функция.
    """

    def decorator(func: ReportFunc) -> ReportFunc:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> pd.DataFrame:
            # Выполняем саму функцию отчета
            result: pd.DataFrame = func(*args, **kwargs)

            # Определяем имя файла
            if isinstance(func_or_filename, str):
                filename = func_or_filename
            else:
                filename = None

            if filename is None:
                default_name = f"report_{func.__name__}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            else:
                default_name = filename

            if not os.path.splitext(default_name)[1]:
                default_name += ".json"

            try:
                dir_name = os.path.dirname(default_name)
                if dir_name:
                    os.makedirs(dir_name, exist_ok=True)

                data_to_save: List[Dict[str, Any]] = result.to_dict(orient="records")

                with open(default_name, "w", encoding="utf-8") as f:
                    json.dump(data_to_save, f, ensure_ascii=False, indent=4, default=str)
                logger.info(f"Отчет успешно сохранен в файл: {default_name}")
            except Exception as e:
                logger.error(f"Ошибка при сохранении отчета в файл {default_name}: {e}")

            return result

        return cast(ReportFunc, wrapper)

    # Если аргумент - это функция, значит декоратор вызван без скобок
    if callable(func_or_filename):
        return decorator(func_or_filename)

    return decorator


def _parse_date(date_str: Optional[str] = None) -> datetime:
    """
    Вспомогательная функция для парсинга даты из строки.

    :param date_str: Строка с датой.
    :return: Объект datetime.
    """
    if date_str is None:
        return datetime.now()

    # Пробуем разные популярные форматы
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y"):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    raise ValueError(f"Неверный формат даты: {date_str}")


def _filter_last_3_months(df: pd.DataFrame, date: datetime) -> pd.DataFrame:
    """
    Вспомогательная функция для фильтрации DataFrame за последние 3 месяца.

    :param df: Исходный DataFrame.
    :param date: Конечная дата.
    :return: Отфильтрованный DataFrame.
    """
    df = df.copy()

    if "Дата операции" not in df.columns:
        logger.warning("Колонка 'Дата операции' не найдена в DataFrame")
        return pd.DataFrame()

    # Приводим колонку с датой к формату datetime
    df["Дата операции"] = pd.to_datetime(df["Дата операции"], format="%d.%m.%Y %H:%M:%S", errors="coerce")

    # Вычисляем дату 3 месяца назад
    year = date.year
    month = date.month - 3
    while month <= 0:
        month += 12
        year -= 1

    try:
        start_date = date.replace(year=year, month=month)
    except ValueError:
        # Обработка случая, когда в месяце нет такого числа (например, 31 февраля)
        last_day = calendar.monthrange(year, month)[1]
        start_date = date.replace(year=year, month=month, day=min(date.day, last_day))

    # Фильтруем по диапазону дат (включительно весь день конечной даты)
    # Используем < date + 1 день, чтобы захватить транзакции, произошедшие в течение конечного дня
    mask = (df["Дата операции"] >= start_date) & (df["Дата операции"] < date + pd.Timedelta(days=1))
    return df[mask]


@save_report
def spending_by_category(transactions: pd.DataFrame, category: str, date: Optional[str] = None) -> pd.DataFrame:
    """
    Возвращает траты по заданной категории за последние три месяца (от переданной даты).

    :param transactions: DataFrame с транзакциями.
    :param category: Название категории.
    :param date: Конечная дата в формате строки. Если None, берется текущая дата.
    :return: DataFrame с тратами по месяцам.
    """
    current_date = _parse_date(date)
    df_filtered = _filter_last_3_months(transactions, current_date)

    if df_filtered.empty:
        return pd.DataFrame(columns=["Месяц", "Сумма трат"])

    # Фильтруем по нужной категории
    df_cat = df_filtered[df_filtered["Категория"] == category].copy()

    # Приводим суммы к числовому виду и оставляем только траты (отрицательные значения)
    df_cat["Сумма операции"] = pd.to_numeric(df_cat["Сумма операции"], errors="coerce")
    df_spending = df_cat[df_cat["Сумма операции"] < 0].copy()

    if df_spending.empty:
        return pd.DataFrame(columns=["Месяц", "Сумма трат"])

    # Группируем траты по месяцам
    df_spending["Месяц"] = df_spending["Дата операции"].dt.to_period("M").astype(str)
    result = df_spending.groupby("Месяц")["Сумма операции"].sum().abs().reset_index()
    result.rename(columns={"Сумма операции": "Сумма трат"}, inplace=True)

    return result


@save_report
def spending_by_weekday(transactions: pd.DataFrame, date: Optional[str] = None) -> pd.DataFrame:
    """
    Возвращает средние траты в каждый из дней недели за последние три месяца.

    :param transactions: DataFrame с транзакциями.
    :param date: Конечная дата в формате строки. Если None, берется текущая дата.
    :return: DataFrame со средними тратами по дням недели.
    """
    current_date = _parse_date(date)
    df_filtered = _filter_last_3_months(transactions, current_date)

    if df_filtered.empty:
        return pd.DataFrame(columns=["День недели", "Средние траты"])

    df_filtered["Сумма операции"] = pd.to_numeric(df_filtered["Сумма операции"], errors="coerce")
    df_spending = df_filtered[df_filtered["Сумма операции"] < 0].copy()

    if df_spending.empty:
        return pd.DataFrame(columns=["День недели", "Средние траты"])

    weekdays_ru = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
    df_spending["День недели"] = df_spending["Дата операции"].dt.dayofweek

    # Считаем сумму трат за каждый конкретный день (на случай, если транзакций за день несколько)
    daily_spending = (
        df_spending.groupby([df_spending["Дата операции"].dt.date, "День недели"])["Сумма операции"]
        .sum()
        .abs()
        .reset_index()
    )

    # Находим среднее значение трат по дням недели
    result = daily_spending.groupby("День недели")["Сумма операции"].mean().reset_index()
    result.rename(columns={"Сумма операции": "Средние траты"}, inplace=True)

    # Подставляем русские названия дней недели
    result["День недели"] = result["День недели"].map({i: name for i, name in enumerate(weekdays_ru)})

    # Сортируем по порядку дней недели (Пн -> Вс)
    result["sort_key"] = result["День недели"].map({name: i for i, name in enumerate(weekdays_ru)})
    result = result.sort_values("sort_key").drop("sort_key", axis=1).reset_index(drop=True)

    return result


@save_report
def spending_by_workday(transactions: pd.DataFrame, date: Optional[str] = None) -> pd.DataFrame:
    """
    Выводит средние траты в рабочий и в выходной день за последние три месяца.

    :param transactions: DataFrame с транзакциями.
    :param date: Конечная дата в формате строки. Если None, берется текущая дата.
    :return: DataFrame со средними тратами по типам дней (рабочий/выходной).
    """
    current_date = _parse_date(date)
    df_filtered = _filter_last_3_months(transactions, current_date)

    if df_filtered.empty:
        return pd.DataFrame(columns=["Тип дня", "Средние траты"])

    df_filtered["Сумма операции"] = pd.to_numeric(df_filtered["Сумма операции"], errors="coerce")
    df_spending = df_filtered[df_filtered["Сумма операции"] < 0].copy()

    if df_spending.empty:
        return pd.DataFrame(columns=["Тип дня", "Средние траты"])

    # 0-4 - рабочие дни, 5-6 - выходные
    df_spending["Тип дня"] = df_spending["Дата операции"].dt.dayofweek.apply(
        lambda x: "Выходной" if x >= 5 else "Рабочий"
    )

    # Считаем сумму трат за каждый день
    daily_spending = (
        df_spending.groupby([df_spending["Дата операции"].dt.date, "Тип дня"])["Сумма операции"]
        .sum()
        .abs()
        .reset_index()
    )

    # Находим среднее значение трат по типу дня
    result = daily_spending.groupby("Тип дня")["Сумма операции"].mean().reset_index()
    result.rename(columns={"Сумма операции": "Средние траты"}, inplace=True)

    return result
