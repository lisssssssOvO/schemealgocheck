"""Пограничные случаи: терминаторы, сходящиеся ветки, раскладка."""

from app.services.validator import validate_schema
from .conftest import node, edge, terminator, codes


def positioned(node_id: str, node_type: str, x: int, y: int) -> dict:
    return {
        "id": node_id,
        "type": "gost",
        "position": {"x": x, "y": y},
        "width": 150,
        "height": 60,
        # Подпись не относится к раскладке, но блоки должны быть подписаны.
        "data": {"nodeType": node_type, "label": node_id},
    }


def test_valid_schema_has_no_errors() -> None:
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
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
        edge("e3", "p1", "t1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "start_has_incoming" in codes(errors), errors
    incoming = [e for e in errors if e["code"] == "start_has_incoming"]
    assert incoming[0]["element_id"] == "t1", incoming


def test_terminator_end_with_outgoing_is_an_error() -> None:
    nodes = [
        terminator("t1", "Начало"),
        node("p1", "process"),
        terminator("t2", "Конец"),
        terminator("t3", "Конец"),
    ]
    edges = [
        edge("e1", "t1", "p1"),
        edge("e2", "p1", "t2"),
        edge("e3", "t2", "t3"),
    ]

    errors = validate_schema(nodes, edges)

    assert "end_has_outgoing" in codes(errors), errors
    outgoing = [e for e in errors if e["code"] == "end_has_outgoing"]
    assert outgoing[0]["element_id"] == "t2", outgoing


def test_two_terminator_starts_trigger_start_count() -> None:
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
    top_down = [
        positioned("start", "start", 100, 0),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 400),
    ]
    bottom_up = [
        positioned("start", "start", 100, 400),
        positioned("p1", "process", 100, 200),
        positioned("end1", "end", 100, 0),
    ]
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
        edge("e4", "a", "merge"),
        edge("e5", "b", "merge"),
        edge("e6", "merge", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"сходящиеся ветви допустимы: {errors}"
    assert "node_degree" not in codes(errors)


def test_merging_branches_into_decision_is_valid() -> None:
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
        edge("e5", "b", "d2"),
        edge("e6", "d2", "end1", "да"),
        edge("e7", "d2", "end2", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"слияние веток в решение допустимо: {errors}"
    assert "decision_incoming" not in codes(errors)
