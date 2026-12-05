"""Структурные проверки схемы."""

from app.services.validator import validate_schema
from .conftest import node, edge, codes


def test_branch_directly_from_decision() -> None:
    nodes = [
        node("start", "start"),
        node("a", "process"),
        node("d", "decision"),
        node("b", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "a"),
        edge("e2", "a", "d"),
        edge("e3", "d", "b", "да"),
        edge("e4", "d", "end2", "нет"),
        edge("e5", "b", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"схема с прямым ветвлением должна проходить: {errors}"


def test_decision_with_three_branches() -> None:
    nodes = [
        node("start", "start"),
        node("d", "decision"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d"),
        edge("e2", "d", "end1", "да"),
        edge("e3", "d", "end2", "нет"),
        edge("e4", "d", "end3", "ошибка"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"три подписанные ветви корректны: {errors}"


def test_missing_start() -> None:
    nodes = [node("p1", "process"), node("end1", "end")]
    edges = [edge("e1", "p1", "end1")]

    errors = validate_schema(nodes, edges)

    assert "start_missing" in codes(errors)
    assert errors[0]["element_id"] is None


def test_missing_end() -> None:
    nodes = [node("start", "start"), node("p1", "process")]
    edges = [edge("e1", "start", "p1")]

    errors = validate_schema(nodes, edges)

    assert "end_missing" in codes(errors)


def test_decision_requires_labelled_branches() -> None:
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    label_errors = [
        error for error in errors if error["code"] == "decision_label_missing"
    ]
    assert len(label_errors) == 1
    assert label_errors[0]["element_id"] == "e3"

    edges[2]["label"] = "   "
    errors = validate_schema(nodes, edges)
    assert "decision_label_missing" in codes(errors)

    single = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    single_edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
    ]

    errors = validate_schema(single, single_edges)

    degree_errors = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree_errors) == 1, errors
    assert degree_errors[0]["element_id"] == "d1", degree_errors
    assert "исходящих" in degree_errors[0]["message"], degree_errors[0]


def test_all_linear_shapes_have_single_in_out() -> None:
    new_types = ["data", "io"]

    for node_type in new_types:
        nodes = [
            node("start", "start"),
            node("n1", node_type),
            node("end1", "end"),
        ]
        edges = [
            edge("e1", "start", "n1"),
            edge("e2", "n1", "end1"),
        ]

        errors = validate_schema(nodes, edges)

        assert errors == [], f"тип {node_type} не должен давать ошибок: {errors}"


def test_new_shape_without_connection_is_an_error() -> None:
    nodes = [
        node("start", "start"),
        node("data1", "data"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    codes_set = codes(errors)
    assert "node_degree" in codes_set, f"получено: {codes_set}"
    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "data1" for e in degree), degree


def test_process_without_input_is_still_an_error() -> None:
    nodes = [
        node("start", "start"),
        node("orphan", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "end"),
        edge("e2", "orphan", "end"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "orphan" for e in degree), errors


def test_process_with_two_outputs_is_still_an_error() -> None:
    nodes = [
        node("start", "start"),
        node("p", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p"),
        edge("e2", "p", "end1"),
        edge("e3", "p", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "p" for e in degree), errors


def test_duplicate_id_is_reported() -> None:
    nodes = [
        node("start", "start"),
        node("dup", "process"),
        node("dup", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "dup"),
        edge("e2", "dup", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_id" in codes(errors), errors
    duplicate = [e for e in errors if e["code"] == "duplicate_id"]
    assert duplicate[0]["element_id"] == "dup", duplicate


def test_duplicate_id_is_reported_once_per_repeat() -> None:
    nodes = [
        node("start", "start"),
        node("x", "process"),
        node("x", "process"),
        node("x", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "x"),
        edge("e2", "x", "end"),
    ]

    errors = validate_schema(nodes, edges)

    duplicates = [e for e in errors if e["code"] == "duplicate_id"]
    assert len(duplicates) == 2, duplicates


def test_unique_ids_do_not_trigger_duplicate() -> None:
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_id" not in codes(errors), errors


def test_decision_with_one_output_reports_node_degree() -> None:
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree) == 1, errors
    assert degree[0]["element_id"] == "d1"
    assert "исходящ" in degree[0]["message"], degree[0]["message"]


def test_decision_with_three_outputs_is_valid() -> None:
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "нет"),
        edge("e4", "d1", "end3", "иначе"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"три ветви допустимы: {errors}"


def test_node_degree_message_mentions_outputs_only() -> None:
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "p1", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert degree, errors
    message = degree[0]["message"]
    assert "исходящ" in message, message
    assert "и 1" not in message, message


def test_missing_input_reports_node_degree() -> None:
    nodes = [
        node("start", "start"),
        node("orphan", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "end1"),
        edge("e2", "orphan", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "orphan" for e in degree), errors


# --- Пустые подписи блоков -----------------------------------------


def test_empty_process_label_is_reported() -> None:
    """Пустой process — ошибка empty_node_label."""
    nodes = [
        node("start", "start"),
        node("p1", "process", ""),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_node_label" in codes(errors), errors
    empty = [e for e in errors if e["code"] == "empty_node_label"]
    assert empty[0]["element_id"] == "p1", empty
    assert "отсутствует текст" in empty[0]["message"], empty[0]


def test_empty_decision_label_is_reported() -> None:
    """Пустой decision — ошибка empty_node_label."""
    nodes = [
        node("start", "start"),
        node("d1", "decision", "   "),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    empty = [e for e in errors if e["code"] == "empty_node_label"]
    assert empty, errors
    assert empty[0]["element_id"] == "d1", empty


def test_empty_data_and_predefined_labels_are_reported() -> None:
    """Пустые data и predefined тоже без текста."""
    nodes = [
        node("start", "start"),
        node("dat", "data", ""),
        node("pr", "predefined", ""),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "dat"),
        edge("e2", "dat", "pr"),
        edge("e3", "pr", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    ids = {e["element_id"] for e in errors if e["code"] == "empty_node_label"}
    assert ids == {"dat", "pr"}, errors


def test_empty_predefined_has_no_duplicate_error() -> None:
    """У пустого predefined ровно одна ошибка — empty_node_label."""
    nodes = [
        node("start", "start"),
        node("pr", "predefined", ""),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "pr"),
        edge("e2", "pr", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    for_pr = [e["code"] for e in errors if e["element_id"] == "pr"]
    assert for_pr == ["empty_node_label"], errors


def test_loop_bounds_are_not_checked_for_empty_label() -> None:
    """У границ цикла пустая подпись допустима: есть свои поля."""
    nodes = [
        node("start", "start"),
        node("init", "process", "i = 0"),
        {
            "id": "ls",
            "type": "loop_start",
            "data": {
                "label": "",
                "nodeType": "loop_start",
                "loopName": "L",
                "condition": "i < 10",
            },
        },
        node("body", "process", "i = i + 1"),
        {
            "id": "le",
            "type": "loop_end",
            "data": {"label": "", "nodeType": "loop_end", "loopName": "L"},
        },
        node("end1", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_node_label" not in codes(errors), errors


def test_signed_blocks_have_no_empty_label_errors() -> None:
    """Подписанная схема не даёт empty_node_label."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("d1", "decision"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "d1"),
        edge("e3", "d1", "end1", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_node_label" not in codes(errors), errors
