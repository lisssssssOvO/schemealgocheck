"""Проверки подпрограмм и предопределённых процессов."""

from app.services.validator import validate_schema
from .conftest import node, edge, terminator, codes


def subprogram_nodes(body: bool = True) -> tuple[list, list]:
    nodes = [
        terminator("sub_in", "sort"),
    ]
    edges: list = []
    if body:
        nodes.append(node("sub_body", "process"))
        edges.append(edge("se1", "sub_in", "sub_body"))
        nodes.append(terminator("sub_out", "sort"))
        edges.append(edge("se2", "sub_body", "sub_out"))
    else:
        nodes.append(terminator("sub_out", "sort"))
        edges.append(edge("se1", "sub_in", "sub_out"))
    return nodes, edges


def main_schema_with_predefined(ref: str = "sort") -> tuple[list, list]:
    nodes = [
        node("start", "start"),
        node("call", "predefined", ref),
        node("after", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("me1", "start", "call"),
        edge("me2", "call", "after"),
        edge("me3", "after", "end"),
    ]
    return nodes, edges


def test_predefined_with_existing_subprogram_is_valid() -> None:
    nodes = [
        node("start", "start"),
        node("n1", "predefined", "sort"),
        node("end1", "end"),
        terminator("sub_in", "sort"),
        node("sub_body", "process"),
        terminator("sub_out", "sort"),
    ]
    edges = [
        edge("e1", "start", "n1"),
        edge("e2", "n1", "end1"),
        edge("e3", "sub_in", "sub_body"),
        edge("e4", "sub_body", "sub_out"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"predefined со своей подпрограммой: {errors}"


def test_predefined_unmatched_is_reported() -> None:
    nodes, edges = main_schema_with_predefined("sort")

    errors = validate_schema(nodes, edges)

    assert "predefined_unmatched" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "predefined_unmatched"]
    assert unmatched[0]["element_id"] == "call", unmatched
    assert "sort" in unmatched[0]["message"], unmatched


def test_predefined_without_name_is_not_checked() -> None:
    nodes, edges = main_schema_with_predefined("")

    errors = validate_schema(nodes, edges)

    assert "predefined_unmatched" not in codes(errors), errors


def test_predefined_unmatched_ignores_case_and_spaces() -> None:
    nodes, edges = main_schema_with_predefined("  SORT ")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    assert "predefined_unmatched" not in codes(errors), errors


def test_subprogram_unmatched_is_reported() -> None:
    nodes = [terminator("sub_in", "sort")]

    errors = validate_schema(nodes, [])

    assert "subprogram_unmatched" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "subprogram_unmatched"]
    assert unmatched[0]["element_id"] == "sub_in", unmatched
    assert "sort" in unmatched[0]["message"], unmatched


def test_subprogram_duplicate_is_reported() -> None:
    nodes = [
        terminator("sub_a", "sort"),
        terminator("sub_b", "sort"),
        terminator("sub_c", "sort"),
    ]
    edges = [
        edge("se1", "sub_a", "sub_b"),
        edge("se2", "sub_b", "sub_c"),
    ]

    errors = validate_schema(nodes, edges)

    assert "subprogram_duplicate" in codes(errors), errors
    duplicate = [e for e in errors if e["code"] == "subprogram_duplicate"]
    assert duplicate[0]["element_id"] == "sub_a", duplicate
    assert "sort" in duplicate[0]["message"], duplicate


def test_subprogram_body_empty_is_reported() -> None:
    nodes, edges = subprogram_nodes(body=False)

    errors = validate_schema(nodes, edges)

    assert "subprogram_body_empty" in codes(errors), errors
    empty = [e for e in errors if e["code"] == "subprogram_body_empty"]
    assert "sort" in empty[0]["message"], empty
    assert "пустое" in empty[0]["message"], empty
    assert empty[0]["element_id"] == "sub_in", empty


def test_subprogram_with_body_is_valid() -> None:
    main_nodes, main_edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(main_nodes + sub_nodes, main_edges + sub_edges)

    assert errors == [], f"подпрограмма корректна: {errors}"


def test_subprogram_escape_is_reported() -> None:
    main_nodes, main_edges = main_schema_with_predefined("sort")
    nodes, edges = subprogram_nodes()
    edges.append(edge("se3", "sub_body", "after"))

    errors = validate_schema(main_nodes + nodes, main_edges + edges)

    escape = [e for e in errors if e["code"] == "subprogram_escape"]
    assert escape, errors
    assert escape[0]["element_id"] == "sub_body", escape
    assert "sort" in escape[0]["message"], escape
    assert "наружу" in escape[0]["message"], escape


def test_subprogram_escape_to_other_subprogram_is_reported() -> None:
    nodes, edges = subprogram_nodes()
    nodes += [
        terminator("other_in", "other"),
        node("other_body", "process"),
        terminator("other_out", "other"),
    ]
    edges += [
        edge("oe1", "other_in", "other_body"),
        edge("oe2", "other_body", "other_out"),
        edge("se3", "sub_body", "other_body"),
    ]

    errors = validate_schema(nodes, edges)

    escape = [e for e in errors if e["code"] == "subprogram_escape"]
    assert escape, errors
    assert escape[0]["element_id"] == "sub_body", escape
    assert "sort" in escape[0]["message"], escape


def test_subprogram_escape_message_has_no_node_ids() -> None:
    main_nodes = [
        node("start", "start"),
        node("call", "predefined", "sort"),
        node("node_1795546651628_7", "process"),
        node("end", "end"),
    ]
    main_edges = [
        edge("me1", "start", "call"),
        edge("me2", "call", "node_1795546651628_7"),
        edge("me3", "node_1795546651628_7", "end"),
    ]
    nodes, edges = subprogram_nodes()
    edges.append(edge("se3", "sub_body", "node_1795546651628_7"))

    errors = validate_schema(main_nodes + nodes, main_edges + edges)

    escape = [e for e in errors if e["code"] == "subprogram_escape"]
    assert escape, errors
    message = escape[0]["message"]
    assert "node_" not in message, message
    assert "sort" in message, message


def test_predefined_requires_single_output() -> None:
    nodes, edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()
    nodes.append(node("extra", "process"))
    edges.append(edge("me3", "call", "extra"))

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "call" for e in degree), errors


def test_predefined_requires_incoming() -> None:
    nodes, edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()
    edges = [edge("me1", "start", "end"), edge("me2", "call", "end")]

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "call" for e in degree), errors


def test_subprogram_nodes_are_not_unreachable() -> None:
    nodes, edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(nodes + sub_nodes, edges + sub_edges)

    unreachable = [e for e in errors if e["code"] == "unreachable_node"]
    assert unreachable == [], errors


def test_declared_only_subprogram_is_not_unreachable() -> None:
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end", "end"),
        terminator("sub_in", "sort"),
        node("sub_b1", "process"),
        node("sub_b2", "process"),
        terminator("sub_out", "sort"),
    ]
    edges = [
        edge("m1", "start", "p1"),
        edge("m2", "p1", "end"),
        edge("s1", "sub_in", "sub_b1"),
        edge("s2", "sub_b1", "sub_b2"),
        edge("s3", "sub_b2", "sub_out"),
    ]

    errors = validate_schema(nodes, edges)

    unreachable = [e for e in errors if e["code"] == "unreachable_node"]
    assert unreachable == [], errors


def test_start_end_terminators_are_not_subprograms() -> None:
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

    assert errors == [], errors
    assert "subprogram_unmatched" not in codes(errors)
    assert "subprogram_duplicate" not in codes(errors)
    assert "subprogram_unused" not in codes(errors)


# --- Неиспользуемые подпрограммы ---------------------------------


def test_subprogram_without_call_is_unused() -> None:
    """Подпрограмма объявлена, но predefined её не вызывает."""
    nodes, edges = subprogram_nodes()

    errors = validate_schema(nodes, edges)

    unused = [e for e in errors if e["code"] == "subprogram_unused"]
    assert unused, errors
    assert unused[0]["element_id"] == "sub_in", unused
    assert "sort" in unused[0]["message"], unused
    assert "не вызывается" in unused[0]["message"], unused


def test_called_subprogram_is_not_unused() -> None:
    """Подпрограмма с вызовом через predefined не считается лишней."""
    main_nodes, main_edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(main_nodes + sub_nodes, main_edges + sub_edges)

    assert "subprogram_unused" not in codes(errors), errors


def test_subprogram_unused_reports_first_boundary() -> None:
    """Ошибка указывает на первую границу подпрограммы."""
    nodes = [
        terminator("foo_in", "foo"),
        node("foo_body", "process"),
        terminator("foo_out", "foo"),
    ]
    edges = [
        edge("f1", "foo_in", "foo_body"),
        edge("f2", "foo_body", "foo_out"),
    ]

    errors = validate_schema(nodes, edges)

    unused = [e for e in errors if e["code"] == "subprogram_unused"]
    assert unused, errors
    assert unused[0]["element_id"] == "foo_in", unused


def test_one_of_two_subprograms_can_be_unused() -> None:
    """Каждая подпрограмма проверяется независимо."""
    main_nodes, main_edges = main_schema_with_predefined("sort")
    sub_nodes, sub_edges = subprogram_nodes()
    sub_nodes += [
        terminator("other_in", "other"),
        node("other_body", "process"),
        terminator("other_out", "other"),
    ]
    sub_edges += [
        edge("oe1", "other_in", "other_body"),
        edge("oe2", "other_body", "other_out"),
    ]

    errors = validate_schema(main_nodes + sub_nodes, main_edges + sub_edges)

    unused = [e for e in errors if e["code"] == "subprogram_unused"]
    assert len(unused) == 1, errors
    assert "other" in unused[0]["message"], unused
    assert "sort" not in unused[0]["message"], unused


def test_subprogram_unused_ignores_case_and_spaces() -> None:
    """Вызов «  SORT » считается вызовом подпрограммы «sort»."""
    main_nodes, main_edges = main_schema_with_predefined("  SORT ")
    sub_nodes, sub_edges = subprogram_nodes()

    errors = validate_schema(main_nodes + sub_nodes, main_edges + sub_edges)

    assert "subprogram_unused" not in codes(errors), errors
    assert "predefined_unmatched" not in codes(errors), errors
