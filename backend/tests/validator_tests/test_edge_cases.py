"""Пограничные случаи: терминаторы, сходящиеся ветки, раскладка.

Распознавание роли терминатора по тексту, схождение ветвей,
независимость результата от координат блоков и отсутствие
устаревших кодов ошибок.
"""

from app.services.validator import validate_schema
from .conftest import node, edge, terminator, codes


def positioned(node_id: str, node_type: str, x: int, y: int) -> dict:
    """Узел с координатами: нужен для проверки раскладки блоков."""
    return {
        "id": node_id,
        "type": "gost",
        "position": {"x": x, "y": y},
        "width": 150,
        "height": 60,
        "data": {"nodeType": node_type},
    }


def test_valid_schema_has_no_errors() -> None:
    """Корректная схема: начало, процесс, решение с двумя ветвями, два конца."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("d1", "decision"),
        node("p2", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "d1"),
        edge("e3", "d1", "p2", "да"),
        edge("e4", "d1", "end2", "нет"),
        edge("e5", "p2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"ожидалось отсутствие ошибок, получено: {errors}"


def test_terminator_roles_by_text() -> None:
    """Терминаторы «Начало» и «Конец» распознаются по надписи."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"терминаторы по тексту должны работать: {errors}"


def test_terminator_role_is_case_insensitive() -> None:
    """Регистр надписи не важен: «НАЧАЛО», «конец», «START», «end»."""
    variants = [
        ("НАЧАЛО", "КОНЕЦ"),
        ("начало", "конец"),
        ("Start", "End"),
        ("start", "end"),
    ]

    for start_text, end_text in variants:
        nodes = [
            terminator("t1", start_text),
            node("p1", "process"),
            terminator("t2", end_text),
        ]
        edges = [
            edge("e1", "t1", "p1"),
            edge("e2", "p1", "t2"),
        ]

        errors = validate_schema(nodes, edges)

        assert errors == [], f"вариант «{start_text}/{end_text}»: {errors}"


def test_terminator_without_role_becomes_subprogram_bound() -> None:
    """Терминатор с именем подпрограммы — её граница, а не ошибка роли.

    «Финиш» не похоже на «Начало»/«Конец», значит это имя подпрограммы.
    Пара отсутствует, поэтому ошибка — subprogram_unmatched, а не
    invalid_terminator.
    """
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Финиш"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_terminator" not in codes(errors), errors
    assert "subprogram_unmatched" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "subprogram_unmatched"]
    assert unmatched[0]["element_id"] == "t2", unmatched
    assert "Финиш" in unmatched[0]["message"], unmatched


def test_terminator_without_text_is_invalid() -> None:
    """Терминатор вовсе без текста тоже не даёт определить роль."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_terminator" in codes(errors), errors


def test_terminator_uses_data_text_field() -> None:
    """Роль читается и из data.text, если data.label пуст."""
    nodes = [
        {"id": "t1", "type": "terminator", "data": {"text": "Начало"}},
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {"text": "Конец"}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"data.text должен работать: {errors}"


def test_terminator_start_with_incoming_is_an_error() -> None:
    """У «Начала», распознанного по тексту, не может быть входа."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
        edge("e3", "p1", "t1"),  # вход в начало
    ]

    errors = validate_schema(nodes, edges)

    assert "start_has_incoming" in codes(errors), errors
    incoming = [e for e in errors if e["code"] == "start_has_incoming"]
    assert incoming[0]["element_id"] == "t1", incoming


def test_terminator_end_with_outgoing_is_an_error() -> None:
    """У «Конца», распознанного по тексту, не может быть выхода."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
        terminator("t3", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
        edge("e3", "t2", "t3"),  # выход из конца
    ]

    errors = validate_schema(nodes, edges)

    assert "end_has_outgoing" in codes(errors), errors
    outgoing = [e for e in errors if e["code"] == "end_has_outgoing"]
    assert outgoing[0]["element_id"] == "t2", outgoing


def test_two_terminator_starts_trigger_start_count() -> None:
    """Два терминатора «Начало» — ошибка start_count."""
    nodes = [
        terminator("t1", "Начало"),
        terminator("t2", "Начало"),
        node("p1", "process"),
        terminator("t3", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t3"),
    ]

    errors = validate_schema(nodes, edges)

    assert "start_count" in codes(errors), errors
    counted = [e for e in errors if e["code"] == "start_count"]
    assert counted[0]["element_id"] == "t2", counted


def test_terminator_only_end_triggers_start_missing() -> None:
    """Если есть только «Конец», выводится start_missing."""
    nodes = [
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "start_missing" in codes(errors), errors


def test_legacy_start_type_still_works() -> None:
    """Старый формат с явным типом start/end не сломался."""
    nodes = [
        node("s", "start"),
        node("p1", "process"),
        node("e", "end"),
    ]
    edges = [
        edge("e1", "s", "p1"),
        edge("e2", "p1", "e"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"старые типы должны работать: {errors}"


def test_empty_terminator_is_invalid() -> None:
    """Пустой терминнатор (добавлен из панели) — invalid_terminator."""
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {"nodeType": "terminator", "label": ""}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_terminator" in codes(errors), errors
    invalid = [e for e in errors if e["code"] == "invalid_terminator"]
    assert invalid[0]["element_id"] == "t2", invalid


def test_terminator_with_nodeType_field() -> None:
    """Формат фронтенда: тип в data.nodeType, а не в корне."""
    nodes = [
        {"id": "t1", "type": "terminator", "data": {"nodeType": "terminator", "label": "Начало"}},
        node("p1", "process"),
        {"id": "t2", "type": "terminator", "data": {"nodeType": "terminator", "label": "Конец"}},
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"формат фронтенда должен работать: {errors}"


def test_arrangement_does_not_affect_validation() -> None:
    """Координаты блоков не влияют на результат проверки.

    Геометрическая проверка edge_direction удалена: поток алгоритма
    задаётся связями, а не экранными координатами. Одна и та же
    схема должна проходить независимо от раскладки.
    """
    # Блоки сверху вниз.
    top_down = [
        positioned("start", "start", 100, 0),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 400),
    ]
    # Те же связи, но блоки «вверх ногами».
    bottom_up = [
        positioned("start", "start", 100, 400),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 0),
    ]
    # И «в линию сбоку».
    sideways = [
        positioned("start", "start", 100, 0),
        positioned("p1", "process", 500, 0),
        positioned("end1", "end", 900, 0),
    ]

    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    for name, layout in (
        ("сверху вниз", top_down),
        ("снизу вверх", bottom_up),
        ("сбоку", sideways),
    ):
        errors = validate_schema(layout, edges)
        assert errors == [], f"раскладка «{name}» не должна давать ошибок: {errors}"


def test_edge_direction_code_is_gone() -> None:
    """Кода edge_direction больше нет в списке возможных ошибок."""
    nodes = [
        positioned("start", "start", 100, 400),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 0),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "edge_direction" not in codes(errors), errors


def test_merging_branches_into_process_is_valid() -> None:
    """Две ветви сходятся в один блок «процесс» — это корректно.

    По ГОСТ 4.2.3 ветви могут сходиться, поэтому у линейного блока
    допускается несколько входов. Выход по-прежнему один.
    """
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("a", "process"),
        node("b", "process"),
        node("merge", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "a", "да"),
        edge("e3", "d", "b", "нет"),
        # Обе ветви приходят в один блок.
        edge("e4", "a", "merge"),
        edge("e5", "b", "merge"),
        edge("e6", "merge", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"сходящиеся ветви допустимы: {errors}"
    assert "node_degree" not in codes(errors)


def test_merging_branches_into_decision_is_valid() -> None:
    """К блоку «решение» может вести несколько стрелок."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("a", "process"),
        node("b", "process"),
        node("d2", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "a", "да"),
        edge("e3", "d1", "b", "нет"),
        edge("e4", "a", "d2"),
        edge("e5", "b", "d2"),  # второй вход в решение
        edge("e6", "d2", "end1", "да"),
        edge("e7", "d2", "end2", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"слияние веток в решение допустимо: {errors}"
    assert "decision_incoming" not in codes(errors)
