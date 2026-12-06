"""Базовые структурные правила: начало, конец, решение."""

import pytest

from app.services.validator import validate_schema

from .conftest import codes, edge, node, simple


def test_valid_schema_has_no_errors():
    assert codes(validate_schema(*simple())) == set()


def test_start_required():
    nodes = [node("p", "process"), node("e", "end")]
    assert "start_missing" in codes(validate_schema(nodes, [edge("e1", "p", "e")]))


def test_end_required():
    nodes = [node("s", "start"), node("p", "process")]
    assert "end_missing" in codes(validate_schema(nodes, [edge("e1", "s", "p")]))


def test_two_starts_reported():
    nodes = [node("s1", "start"), node("s2", "start"), node("e", "end")]
    edges = [edge("e1", "s1", "e"), edge("e2", "s2", "e")]
    assert "start_count" in codes(validate_schema(nodes, edges))


def test_start_has_no_incoming():
    nodes, edges = simple()
    edges = edges + [edge("e3", "p", "s")]
    assert "start_has_incoming" in codes(validate_schema(nodes, edges))


def test_end_has_no_outgoing():
    nodes, edges = simple()
    edges = edges + [edge("e3", "e", "p")]
    assert "end_has_outgoing" in codes(validate_schema(nodes, edges))


def decision_schema():
    return (
        [
            node("s", "start"),
            node("d", "decision"),
            node("e1", "end"),
            node("e2", "end"),
        ],
        [edge("x1", "s", "d")],
    )


def test_decision_yes_no_valid():
    nodes, edges = decision_schema()
    edges = edges + [edge("x2", "d", "e1", "да"), edge("x3", "d", "e2", "нет")]
    assert codes(validate_schema(nodes, edges)) == set()


@pytest.mark.parametrize(
    "labels, code",
    [
        (("да", "0"), "invalid_decision_pair"),
        (("да", "1"), "invalid_decision_pair"),
        (("да", "да"), "duplicate_decision_label"),
        (("да", None), "decision_label_missing"),
    ],
)
def test_decision_branch_labels(labels, code):
    nodes, edges = decision_schema()
    edges = edges + [edge("x2", "d", "e1", labels[0]), edge("x3", "d", "e2", labels[1])]
    assert code in codes(validate_schema(nodes, edges))


def test_decision_requires_exactly_two_branches():
    nodes = [
        node("s", "start"),
        node("d", "decision"),
        node("e1", "end"),
        node("e2", "end"),
        node("e3", "end"),
    ]
    edges = [
        edge("x1", "s", "d"),
        edge("x2", "d", "e1", "да"),
        edge("x3", "d", "e2", "нет"),
        edge("x4", "d", "e3", "иначе"),
    ]
    assert "node_degree" in codes(validate_schema(nodes, edges))
