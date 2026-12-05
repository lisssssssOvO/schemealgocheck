"""Проверки синтаксиса текста в блоках: присваивания и условия.

Ловит «недописанные» выражения, которые иначе проходят как корректные:

* ``i =`` — присваивание без правой части;
* ``i <`` — сравнение без второго операнда;
* ``< 10`` — сравнение без левого операнда.
"""

import re
from typing import Any

from .common import _error

# Присваивание: ``x =``, ``x :=``, ``x +=`` и т.п. Захватываем всё после знака.
# Одиночное «=» не должно быть частью «==».
_ASSIGNMENT_RE = re.compile(r"(?<![=!<>])(?::?=|[+\-*/]=)(?!=)")

# Оператор сравнения, с которым работаем.
_COMPARISON_RE = re.compile(r"<=|>=|==|!=|<|>")

# Буква или цифра — признак того, что операнд на месте.
_OPERAND_CHAR_RE = re.compile(r"[^\W_]", re.UNICODE)


def _has_operand(text: str) -> bool:
    """Есть ли в строке хоть что-то, кроме пробелов и скобок."""
    cleaned = text.strip().strip("()").strip()
    return bool(cleaned)


def unclosed_assignment(text: str) -> bool:
    """Есть ли присваивание без правой части: ``i =``."""
    for match in _ASSIGNMENT_RE.finditer(text):
        rest = text[match.end():]
        # Правая часть может продолжаться до конца строки или до «;».
        rhs = rest.split(";")[0]
        if not _has_operand(rhs):
            return True
    return False


def unclosed_comparison(text: str) -> bool:
    """Есть ли сравнение без одного из операндов: ``i <`` или ``< 10``."""
    for match in _COMPARISON_RE.finditer(text):
        left = text[: match.start()]
        right = text[match.end():]
        if not _has_operand(_last_operand(left)):
            return True
        if not _has_operand(_first_operand(right)):
            return True
    return False


def _last_operand(text: str) -> str:
    """Берёт хвост строки до ближайшего разделителя (``and``/``or``/скобка)."""
    parts = re.split(r"\band\b|\bor\b|[()]", text, flags=re.IGNORECASE)
    return parts[-1] if parts else ""


def _first_operand(text: str) -> str:
    """Берёт начало строки до ближайшего разделителя (``and``/``or``/скобка)."""
    parts = re.split(r"\band\b|\bor\b|[()]", text, flags=re.IGNORECASE)
    return parts[0] if parts else ""


# проверяет присваивание в тексте блока, добавляет ошибку при обрыве
def check_assignment(
    errors: list[dict[str, Any]],
    node_id: str,
    text: str,
) -> None:
    if not text:
        return
    if unclosed_assignment(text):
        errors.append(
            _error(
                "invalid_assignment",
                "Незавершенное присваивание: после знака «=» должно быть "
                "значение или выражение",
                node_id,
            )
        )


# проверяет условие цикла на обрыв сравнения
def check_condition(
    errors: list[dict[str, Any]],
    node_id: str,
    condition: str,
) -> None:
    if not condition:
        return
    if unclosed_comparison(condition):
        errors.append(
            _error(
                "invalid_condition",
                "Незавершенное условие: оператор сравнения должен соединять "
                "два операнда",
                node_id,
            )
        )
