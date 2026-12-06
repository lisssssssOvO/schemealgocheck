"""Циклы: условие и переменные."""

import pytest

from app.services.validator import validate_schema

from .conftest import codes, edge, loop, node


def test_valid_loop_has_no_errors():
    assert codes(validate_schema(*loop())) == set()


def test_condition_on_loop_end_is_allowed():
    nodes, edges = loop(condition="", end_condition="i < 10")
    assert codes(validate_schema(nodes, edges)) == set()


@pytest.mark.parametrize(
    "condition, code",
    [
        ("", "loop_condition_invalid"),       # условие не задано
        ("i b", "loop_condition_invalid"),    # нет оператора сравнения
        ("i <", "invalid_condition"),         # оборвано справа
        ("< 10", "invalid_condition"),        # оборвано слева
    ],
)
def test_bad_loop_condition(condition, code):
    nodes, edges = loop(condition=condition)
    assert code in codes(validate_schema(nodes, edges))


def test_condition_in_both_bounds_is_duplicate():
    nodes, edges = loop(condition="i < 10", end_condition="i >= 10")
    assert "loop_condition_duplicate" in codes(validate_schema(nodes, edges))


@pytest.mark.parametrize(
    "init, body, code",
    [
        ("init", "i = i + 1", "loop_var_not_initialized"),
        ("i = 0", "body", "loop_var_not_changed"),
    ],
)
def test_loop_variables(init, body, code):
    nodes, edges = loop(init=init, body=body)
    assert code in codes(validate_schema(nodes, edges))


@pytest.mark.parametrize("expression", ["i = i + 1", "i += 1", "i++", "++i"])
def test_any_increment_counts_as_change(expression):
    nodes, edges = loop(body=expression)
    assert codes(validate_schema(nodes, edges)) == set()


def test_io_block_counts_as_initialization():
    nodes, edges = loop(init="i = 0")
    nodes[1] = {"id": "init", "type": "io", "data": {"label": "ввод i"}}
    assert codes(validate_schema(nodes, edges)) == set()


def test_unclosed_assignment_is_reported():
    nodes, edges = loop(body="i =")
    assert "invalid_assignment" in codes(validate_schema(nodes, edges))


def test_unmatched_loop_bound_is_reported():
    nodes, edges = loop()
    nodes = [n for n in nodes if n["id"] != "le"]
    edges = [e for e in edges if e["source"] != "le" and e["target"] != "le"]
    edges.append(edge("z", "body", "e"))
    assert "unmatched_loop_start" in codes(validate_schema(nodes, edges))


def test_nested_cycles_are_valid():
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
    assert "cycles_partial_overlap" not in codes(validate_schema(nodes, edges))


def test_partially_overlapping_cycles_reported():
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
    assert "cycles_partial_overlap" in codes(validate_schema(nodes, edges))
