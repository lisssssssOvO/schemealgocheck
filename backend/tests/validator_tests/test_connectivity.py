"""Проверки связности и циклов на обратных дугах."""

from app.services.validator import validate_schema
from .conftest import node, edge, codes


def test_unreachable_node_is_reported() -> None:
    nodes = [
        node("start", "start"),
        node("a", "process"),
        node("island", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "a"),
        edge("e2", "a", "end1"),
        edge("e3", "island", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    unreachable = {
        e["element_id"] for e in errors if e["code"] == "unreachable_node"
    }
    assert "island" in unreachable, f"остров должен остаться ошибкой: {errors}"


def test_cycle_decision_process_decision() -> None:
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("p", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("c1", "start", "d"),
        edge("c2", "d", "p", "нет"),
        edge("c3", "p", "d"),
        edge("c4", "d", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"цикл с телом должен быть корректен: {errors}"
    assert "cycle_without_body" not in codes(errors)


def test_decision_cycle_without_body_is_detected() -> None:
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("c1", "start", "d"),
        edge("c2", "d", "d", "повтор"),
        edge("c3", "d", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert "cycle_without_body" in codes(errors), (
        f"цикл decision -> decision без тела: {errors}"
    )


def test_nested_cycles_are_valid() -> None:
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("a", "process"),
        node("d2", "decision"),
        node("b", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "a", "нет"),
        edge("e3", "a", "d2"),
        edge("e4", "d2", "b", "нет"),
        edge("e5", "b", "d2"),
        edge("e6", "d2", "d1", "да"),
        edge("e7", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"вложенные циклы должны проходить, получено: {errors}"
    assert "cycles_partial_overlap" not in codes(errors)


def test_partially_overlapping_cycles() -> None:
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("p2", "process"),
        node("p3", "process"),
        node("p4", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "p2"),
        edge("e3", "p2", "p3"),
        edge("e4", "p3", "p2"),
        edge("e5", "p2", "p4"),
        edge("e6", "p4", "p2"),
        edge("e7", "p3", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "cycles_partial_overlap" in codes(errors), f"коды ошибок: {codes(errors)}"


def test_cycle_with_body_is_valid() -> None:
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("p1", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "p1", "нет"),
        edge("e3", "p1", "d1"),
        edge("e4", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"цикл с телом должен проходить, получено: {errors}"


def test_cycle_without_body_and_dangling_edge() -> None:
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "d1", "повтор"),
        edge("e3", "d1", "end1", "да"),
        edge("e4", "d1", "ghost", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    assert "cycle_without_body" in codes(errors)
    assert "dangling_edge" in codes(errors)

    dangling = [e for e in errors if e["code"] == "dangling_edge"]
    assert dangling[0]["element_id"] == "e4"


