"""Структурные проверки схемы."""

from app.services.validator import validate_schema
from .conftest import node, edge, terminator, codes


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


def test_decision_multi_with_three_branches() -> None:
    nodes = [
        node("start", "start"),
        node("d", "decision_multi"),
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
    assert "две" in degree_errors[0]["message"], degree_errors[0]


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


def test_decision_with_three_outputs_is_reported() -> None:
    """Обычное решение: ровно две ветви, три — ошибка."""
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

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree) == 1, errors
    assert degree[0]["element_id"] == "d1", degree
    assert "две" in degree[0]["message"], degree[0]


# --- Множественное решение (decision_multi) --------------------------


def test_decision_two_labelled_branches_is_valid() -> None:
    """Обычное решение с «да» и «нет» корректно."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"две ветви «да»/«нет» корректны: {errors}"


def test_decision_duplicate_labels_are_reported() -> None:
    """У обычного решения подписи ветвей должны различаться."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "да"),
    ]

    errors = validate_schema(nodes, edges)

    duplicate = [e for e in errors if e["code"] == "duplicate_decision_label"]
    assert duplicate, errors
    assert duplicate[0]["element_id"] == "d1", duplicate


def test_decision_multi_three_labelled_branches_is_valid() -> None:
    """Три подписанные ветви множественного решения корректны."""
    nodes = [
        node("start", "start"),
        node("d1", "decision_multi"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "1"),
        edge("e3", "d1", "end2", "2"),
        edge("e4", "d1", "end3", "3"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"три разные подписи корректны: {errors}"


def test_decision_multi_duplicate_labels_are_reported() -> None:
    """Две одинаковые подписи у множественного решения — ошибка."""
    nodes = [
        node("start", "start"),
        node("d1", "decision_multi"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "1"),
        edge("e3", "d1", "end2", "2"),
        edge("e4", "d1", "end3", "2"),
    ]

    errors = validate_schema(nodes, edges)

    duplicate = [e for e in errors if e["code"] == "duplicate_decision_label"]
    assert len(duplicate) == 1, errors
    assert duplicate[0]["element_id"] == "d1", duplicate
    assert "2" in duplicate[0]["message"], duplicate


def test_decision_multi_without_label_is_reported() -> None:
    """У множественного решения все ветви должны быть подписаны."""
    nodes = [
        node("start", "start"),
        node("d1", "decision_multi"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "1"),
        edge("e3", "d1", "end2"),
    ]

    errors = validate_schema(nodes, edges)

    missing = [e for e in errors if e["code"] == "decision_label_missing"]
    assert missing, errors
    assert missing[0]["element_id"] == "e3", missing


def test_decision_multi_with_one_output_reports_degree() -> None:
    """Множественному решению мало одной ветви."""
    nodes = [
        node("start", "start"),
        node("d1", "decision_multi"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert degree, errors
    assert degree[0]["element_id"] == "d1", degree


def test_decision_multi_ignores_label_case_and_spaces() -> None:
    """«Да» и « да » — одна подпись, повтор."""
    nodes = [
        node("start", "start"),
        node("d1", "decision_multi"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "Да"),
        edge("e3", "d1", "end2", "  да "),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_decision_label" in codes(errors), errors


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


# --- Степени вершин -------------------------------------------------


def test_start_with_incoming_edge_is_reported() -> None:
    """У блока «Начало» не может быть входящих связей."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "p1", "start"),
    ]

    errors = validate_schema(nodes, edges)

    assert "start_has_incoming" in codes(errors), errors
    incoming = [e for e in errors if e["code"] == "start_has_incoming"]
    assert incoming[0]["element_id"] == "start", incoming


def test_end_with_outgoing_edge_is_reported() -> None:
    """У блока «Конец» не может быть исходящих связей."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "end1", "p1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "end_has_outgoing" in codes(errors), errors
    outgoing = [e for e in errors if e["code"] == "end_has_outgoing"]
    assert outgoing[0]["element_id"] == "end1", outgoing


def test_start_requires_exactly_one_output() -> None:
    """У блока «Начало» ровно один выход."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("p2", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "start", "p2"),
        edge("e3", "p1", "end1"),
        edge("e4", "p2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "start" for e in degree), errors


def test_process_with_two_outputs_is_reported() -> None:
    """У процесса ровно один выход."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "p1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert len(degree) == 1, errors
    assert degree[0]["element_id"] == "p1", degree
    assert "одно исходящее" in degree[0]["message"], degree[0]


def test_process_with_many_inputs_is_valid() -> None:
    """Сходиться несколько входов в процесс — допустимо."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("p1", "process"),
        node("p2", "process"),
        node("merge", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "p1", "да"),
        edge("e3", "d1", "p2", "нет"),
        edge("e4", "p1", "merge"),
        edge("e5", "p2", "merge"),
        edge("e6", "merge", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"сходящиеся ветви корректны: {errors}"


def test_end_with_many_inputs_is_valid() -> None:
    """В блок «Конец» может сходиться несколько стрелок."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("p1", "process"),
        node("p2", "process"),
        node("end1", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "p1", "да"),
        edge("e3", "d1", "p2", "нет"),
        edge("e4", "p1", "end1"),
        edge("e5", "p2", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"два входа в конец корректны: {errors}"


# --- Границы подпрограммы -------------------------------------------


def test_subroutine_start_with_two_outputs_is_reported() -> None:
    """Начало подпрограммы имеет ровно один выход."""
    nodes = [
        terminator("sub_in", "foo"),
        node("b1", "process"),
        node("b2", "process"),
        terminator("sub_out", "foo"),
    ]
    edges = [
        edge("f1", "sub_in", "b1"),
        edge("f2", "sub_in", "b2"),
        edge("f3", "b1", "sub_out"),
        edge("f4", "b2", "sub_out"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "sub_in" for e in degree), errors


def test_subroutine_boundary_with_both_edges_is_reported() -> None:
    """Терминатор подпрограммы не может иметь и входы, и выходы."""
    nodes = [
        node("start", "start"),
        node("p1", "process"),
        node("end1", "end"),
        terminator("sub", "foo"),
        node("b1", "process"),
    ]
    edges = [
        edge("e1", "start", "p1"),
        edge("e2", "p1", "end1"),
        edge("e3", "p1", "sub"),
        edge("e4", "sub", "b1"),
        edge("e5", "b1", "end1"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "sub" for e in degree), errors


def test_subroutine_end_with_many_inputs_is_valid() -> None:
    """В конец подпрограммы может сходиться несколько стрелок."""
    nodes = [
        terminator("sub_in", "foo"),
        node("b1", "process"),
        node("b2", "process"),
        terminator("sub_out", "foo"),
    ]
    edges = [
        edge("f1", "sub_in", "b1"),
        edge("f2", "b1", "b2"),
        edge("f3", "b2", "sub_out"),
        edge("f4", "b1", "sub_out"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert not any(e["element_id"] == "sub_out" for e in degree), errors


# --- Подписи обычного решения ---------------------------------------


def test_decision_yes_no_labels_are_valid() -> None:
    """«да»/«нет» — допустимые подписи обычного решения."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"«да»/«нет» корректны: {errors}"


def test_decision_one_zero_labels_are_valid() -> None:
    """«1»/«0» — тоже допустимые подписи."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "1"),
        edge("e3", "d1", "end2", "0"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"«1»/«0» корректны: {errors}"


def test_decision_label_case_insensitive() -> None:
    """«Да» и «НЕТ» допустимы без учёта регистра."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "Да"),
        edge("e3", "d1", "end2", " НЕТ "),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"регистр не важен: {errors}"


def test_decision_condition_label_is_invalid_pair() -> None:
    """«x > 5» и «нет» — не логическая пара."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "x > 5"),
        edge("e3", "d1", "end2", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    invalid = [e for e in errors if e["code"] == "invalid_decision_pair"]
    assert invalid, errors
    assert invalid[0]["element_id"] == "d1", invalid
    assert "логической парой" in invalid[0]["message"], invalid[0]


def test_decision_mixed_formats_is_invalid_pair() -> None:
    """«да» и «0» — смешивание форматов."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "0"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_decision_pair" in codes(errors), errors


def test_decision_one_and_no_is_invalid_pair() -> None:
    """«1» и «нет» — тоже смешивание форматов."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "1"),
        edge("e3", "d1", "end2", "нет"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_decision_pair" in codes(errors), errors


def test_decision_same_labels_are_not_pair() -> None:
    """«да» и «да» — одинаковые подписи, пары нет."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_decision_label" in codes(errors), errors
    # Повтор уже объясняет проблему — вторую ошибку про пару не даём.
    assert "invalid_decision_pair" not in codes(errors), errors


def test_decision_same_numeric_labels_are_not_pair() -> None:
    """«1» и «1» — повтор, а не пара."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "1"),
        edge("e3", "d1", "end2", "1"),
    ]

    errors = validate_schema(nodes, edges)

    assert "duplicate_decision_label" in codes(errors), errors
    assert "invalid_decision_pair" not in codes(errors), errors


def test_decision_yes_no_pair_is_invalid() -> None:
    """«yes»/«no» больше не допустимая пара."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "YES"),
        edge("e3", "d1", "end2", "no"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_decision_pair" in codes(errors), errors


def test_decision_true_false_pair_is_invalid() -> None:
    """«true»/«false» тоже недопустимая пара."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "False"),
        edge("e3", "d1", "end2", "TRUE"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_decision_pair" in codes(errors), errors


def test_decision_reversed_pair_is_valid() -> None:
    """Порядок ветвей не важен: «нет» и «да» — та же пара."""
    nodes = [
        node("start", "start"),
        node("d1", "decision"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "нет"),
        edge("e3", "d1", "end2", "да"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"обратный порядок корректен: {errors}"


def test_decision_multi_is_not_checked_as_pair() -> None:
    """К multiple-решению правило пары не применяется."""
    nodes = [
        node("start", "start"),
        node("d1", "decision_multi"),
        node("end1", "end"),
        node("end2", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "да"),
        edge("e3", "d1", "end2", "0"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_decision_pair" not in codes(errors), errors
    assert errors == [], f"у multiple пара не требуется: {errors}"


def test_decision_multi_arbitrary_labels_are_valid() -> None:
    """Множественному решению любые разные подписи подходят."""
    nodes = [
        node("start", "start"),
        node("d1", "decision_multi"),
        node("end1", "end"),
        node("end2", "end"),
        node("end3", "end"),
    ]
    edges = [
        edge("e1", "start", "d1"),
        edge("e2", "d1", "end1", "x > 5"),
        edge("e3", "d1", "end2", "ошибка"),
        edge("e4", "d1", "end3", "3"),
    ]

    errors = validate_schema(nodes, edges)

    assert "invalid_decision_pair" not in codes(errors), errors
    assert errors == [], f"любые разные подписи допустимы: {errors}"
