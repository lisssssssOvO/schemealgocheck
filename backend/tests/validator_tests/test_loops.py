"""Проверки границ цикла (``loop_start`` / ``loop_end``)."""

from app.services.validator import validate_schema
from .conftest import node, edge, codes


def loop_node(node_id: str, node_type: str, name: str = "", condition: str = "") -> dict:
    data = {"label": node_id}
    if name:
        data["loopName"] = name
    if condition:
        data["condition"] = condition
    return {"id": node_id, "type": node_type, "data": data}


def loop_schema(
    start_name: str = "loop1",
    end_name: str = "loop1",
    start_condition: str = "i < 10",
    end_condition: str = "",
    body_outside: str | None = None,
    init_text: str | None = "i = 0",
    body_text: str | None = "i = i + 1",
) -> tuple[list, list]:
    """Схема с циклом: start -> init -> ls -> body -> le -> end.

    ``init_text`` задаёт инициализацию переменной цикла до входа,
    ``body_text`` — её изменение внутри тела. ``None`` оставляет блок пустым.
    """
    nodes = [
        node("start", "start"),
        node("init", "process", init_text or "init"),
        loop_node("ls", "loop_start", start_name, start_condition),
        node("body", "process", body_text or "body"),
        loop_node("le", "loop_end", end_name, end_condition),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]
    if body_outside:
        nodes.append(node(body_outside, "process"))
        edges.append(edge("e5", "body", body_outside))
        edges.append(edge("e6", body_outside, "end"))
        edges = [e for e in edges if e["id"] != "e4"]
    return nodes, edges


def nested_loops_schema(d_branch_to: str) -> tuple[list, list]:
    nodes = [
        node("start", "start"),
        node("init", "process", "i = 0 j = 0"),
        loop_node("ls_a", "loop_start", "a", "i < 10"),
        node("p1", "process", "i = i + 1"),
        loop_node("ls_b", "loop_start", "b", "j < 5"),
        node("d", "decision"),
        node("body_b", "process", "j = j + 1"),
        loop_node("le_b", "loop_end", "b"),
        node("p2", "process"),
        loop_node("le_a", "loop_end", "a"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls_a"),
        edge("e2", "ls_a", "p1"),
        edge("e3", "p1", "ls_b"),
        edge("e4", "ls_b", "d"),
        edge("e5", "d", "body_b", "да"),
        edge("e6", "body_b", "le_b"),
        edge("e7", "le_b", "p2"),
        edge("e8", "p2", "le_a"),
        edge("e9", "le_a", "end"),
        edge("e10", "d", d_branch_to, "нет"),
    ]
    return nodes, edges


def test_valid_loop_passes() -> None:
    nodes, edges = loop_schema()

    errors = validate_schema(nodes, edges)

    assert errors == [], f"корректный цикл должен проходить: {errors}"


def test_loop_condition_on_end_is_valid() -> None:
    nodes, edges = loop_schema(start_condition="", end_condition="i < 10")

    errors = validate_schema(nodes, edges)

    assert errors == [], f"условие у конца цикла допустимо: {errors}"


def test_loop_name_missing() -> None:
    nodes, edges = loop_schema(start_name="")

    errors = validate_schema(nodes, edges)

    assert "loop_name_mismatch" in codes(errors), errors
    mismatch = [e for e in errors if e["code"] == "loop_name_mismatch"]
    assert any(e["element_id"] == "ls" for e in mismatch), mismatch


def test_loop_name_mismatch() -> None:
    nodes, edges = loop_schema(start_name="loopA", end_name="loopB")

    errors = validate_schema(nodes, edges)

    assert "loop_name_mismatch" in codes(errors), errors
    assert "unmatched_loop_start" in codes(errors), errors
    assert "unmatched_loop_end" in codes(errors), errors


def test_loop_condition_missing_is_invalid() -> None:
    nodes, edges = loop_schema(start_condition="", end_condition="")

    errors = validate_schema(nodes, edges)

    assert "loop_condition_invalid" in codes(errors), errors
    condition = [e for e in errors if e["code"] == "loop_condition_invalid"]
    assert condition[0]["element_id"] == "ls", condition
    assert "не задано" in condition[0]["message"], condition


def test_unmatched_loop_start() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "unmatched_loop_start" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "unmatched_loop_start"]
    assert unmatched[0]["element_id"] == "ls", unmatched


def test_unmatched_loop_end() -> None:
    nodes = [
        node("start", "start"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1", "i < 10"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "body"),
        edge("e2", "body", "le"),
        edge("e3", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "unmatched_loop_end" in codes(errors), errors
    unmatched = [e for e in errors if e["code"] == "unmatched_loop_end"]
    assert unmatched[0]["element_id"] == "le", unmatched


def test_loop_boundaries_degree_is_checked() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "ls", "end"),
        edge("e4", "body", "le"),
        edge("e5", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "ls" for e in degree), degree


def test_loop_start_without_output_reports_degree() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "start", "le"),
        edge("e3", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "ls" for e in degree), degree


def test_nested_loops_are_valid() -> None:
    nodes = [
        node("start", "start"),
        node("init", "process", "i = 0 j = 0"),
        loop_node("ls1", "loop_start", "outer", "i < 10"),
        node("a", "process", "i = i + 1"),
        loop_node("ls2", "loop_start", "inner", "j < 5"),
        node("b", "process", "j = j + 1"),
        loop_node("le2", "loop_end", "inner"),
        node("c", "process"),
        loop_node("le1", "loop_end", "outer"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls1"),
        edge("e2", "ls1", "a"),
        edge("e3", "a", "ls2"),
        edge("e4", "ls2", "b"),
        edge("e5", "b", "le2"),
        edge("e6", "le2", "c"),
        edge("e7", "c", "le1"),
        edge("e8", "le1", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"вложенные циклы должны проходить: {errors}"
    assert "improper_loop_nesting" not in codes(errors)


def test_sequential_loops_are_valid() -> None:
    nodes = [
        node("start", "start"),
        node("init1", "process", "i = 0"),
        loop_node("ls1", "loop_start", "first", "i < 10"),
        node("a", "process", "i = i + 1"),
        loop_node("le1", "loop_end", "first"),
        node("init2", "process", "j = 0"),
        loop_node("ls2", "loop_start", "second", "j < 5"),
        node("b", "process", "j = j + 1"),
        loop_node("le2", "loop_end", "second"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init1"),
        edge("e1", "init1", "ls1"),
        edge("e2", "ls1", "a"),
        edge("e3", "a", "le1"),
        edge("e4", "le1", "init2"),
        edge("e5", "init2", "ls2"),
        edge("e6", "ls2", "b"),
        edge("e7", "b", "le2"),
        edge("e8", "le2", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"последовательные циклы корректны: {errors}"


def test_improper_loop_nesting_is_reported() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls1", "loop_start", "outer", "i < 10"),
        node("a", "process"),
        loop_node("ls2", "loop_start", "inner", "j < 5"),
        node("b", "process"),
        loop_node("le1", "loop_end", "outer"),
        node("c", "process"),
        loop_node("le2", "loop_end", "inner"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls1"),
        edge("e2", "ls1", "a"),
        edge("e3", "a", "ls2"),
        edge("e4", "ls2", "b"),
        edge("e5", "b", "le1"),
        edge("e6", "le1", "c"),
        edge("e7", "c", "le2"),
        edge("e8", "le2", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "improper_loop_nesting" in codes(errors), errors


def test_loop_escape_is_reported() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("d", "decision"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("outside", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "d"),
        edge("e3", "d", "body", "да"),
        edge("e4", "body", "le"),
        edge("e5", "d", "outside", "нет"),
        edge("e6", "le", "end"),
        edge("e7", "outside", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_escape" in codes(errors), errors
    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape[0]["element_id"] == "d", escape


def test_closed_loop_has_no_escape() -> None:
    nodes = [
        node("start", "start"),
        node("init", "process", "i = 0"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process", "i = i + 1"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_escape" not in codes(errors), errors
    assert errors == [], f"замкнутый цикл корректен: {errors}"


def test_loop_boundary_accepts_multiple_inputs() -> None:
    nodes = [
        node("start", "start"),
        node("init", "process", "i = 0"),
        node("d", "decision"),
        node("p", "process"),
        node("q", "process"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process", "i = i + 1"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "d"),
        edge("e2", "d", "p", "да"),
        edge("e3", "d", "q", "нет"),
        edge("e4", "p", "ls"),
        edge("e5", "q", "ls"),
        edge("e6", "ls", "body"),
        edge("e7", "body", "le"),
        edge("e8", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert errors == [], f"два входа в цикл допустимы: {errors}"


def test_loop_boundary_without_input_reports_degree() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "body"),
        edge("e2", "body", "le"),
        edge("e3", "le", "end"),
        edge("e4", "ls", "body"),
    ]

    errors = validate_schema(nodes, edges)

    degree = [e for e in errors if e["code"] == "node_degree"]
    assert any(e["element_id"] == "ls" for e in degree), errors


def test_loop_body_must_not_escape_via_decision() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("d", "decision"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("outside", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "d"),
        edge("e3", "d", "body", "да"),
        edge("e4", "body", "le"),
        edge("e5", "d", "outside", "нет"),
        edge("e6", "le", "end"),
        edge("e7", "outside", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_escape" in codes(errors), errors
    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape[0]["element_id"] == "d", escape


def test_loop_condition_duplicate_is_reported() -> None:
    nodes, edges = loop_schema(
        start_condition="i < 10",
        end_condition="i >= 10",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_condition_duplicate" in codes(errors), errors
    duplicate = [e for e in errors if e["code"] == "loop_condition_duplicate"]
    assert duplicate[0]["element_id"] == "ls", duplicate
    assert "только в одном" in duplicate[0]["message"], duplicate[0]


def test_loop_condition_on_start_only_is_valid() -> None:
    nodes, edges = loop_schema(start_condition="i < 10", end_condition="")

    errors = validate_schema(nodes, edges)

    assert "loop_condition_duplicate" not in codes(errors), errors
    assert "loop_condition_invalid" not in codes(errors), errors


def test_loop_condition_on_end_only_is_valid() -> None:
    nodes, edges = loop_schema(start_condition="", end_condition="i >= 10")

    errors = validate_schema(nodes, edges)

    assert "loop_condition_duplicate" not in codes(errors), errors
    assert "loop_condition_invalid" not in codes(errors), errors


def test_loop_name_is_not_taken_from_label() -> None:
    nodes = [
        node("start", "start"),
        {"id": "ls", "type": "loop_start", "data": {"label": "loop1", "condition": "i < 10"}},
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_name_mismatch" in codes(errors), errors


def test_loop_condition_from_label_is_used_for_variables() -> None:
    """Условие берётся из подписи, если поле condition пустое.

    Раньше подпись игнорировалась, но семантическая проверка переменных
    должна видеть выражение, даже если его вписали прямо в блок.
    """
    nodes = [
        node("start", "start"),
        node("init", "process", "i = 0"),
        {"id": "ls", "type": "loop_start", "data": {"label": "i < 10", "loopName": "loop1"}},
        node("body", "process", "i = i + 1"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_condition_invalid" not in codes(errors), errors
    assert errors == [], f"условие из подписи должно работать: {errors}"


def test_empty_loop_body_is_reported() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "le"),
        edge("e3", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_loop_body" in codes(errors), errors
    empty = [e for e in errors if e["code"] == "empty_loop_body"]
    assert empty[0]["element_id"] == "ls", empty
    assert "пустое" in empty[0]["message"], empty[0]
    assert "loop1" in empty[0]["message"], empty[0]


def test_loop_with_body_is_not_empty() -> None:
    nodes, edges = loop_schema()

    errors = validate_schema(nodes, edges)

    assert "empty_loop_body" not in codes(errors), errors


def test_nested_loop_with_inner_cycle_is_not_empty() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls1", "loop_start", "outer", "i < 10"),
        loop_node("ls2", "loop_start", "inner", "j < 5"),
        node("b", "process"),
        loop_node("le2", "loop_end", "inner"),
        loop_node("le1", "loop_end", "outer"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls1"),
        edge("e2", "ls1", "ls2"),
        edge("e3", "ls2", "b"),
        edge("e4", "b", "le2"),
        edge("e5", "le2", "le1"),
        edge("e6", "le1", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "empty_loop_body" not in codes(errors), errors


def test_loop_escape_message_has_no_node_ids() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls", "loop_start", "loop1", "i < 10"),
        node("node_1795546651628_7", "decision"),
        node("body", "process"),
        loop_node("le", "loop_end", "loop1"),
        node("node_1795365826676_9", "process"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls"),
        edge("e2", "ls", "node_1795546651628_7"),
        edge("e3", "node_1795546651628_7", "body", "да"),
        edge("e4", "body", "le"),
        edge("e5", "node_1795546651628_7", "node_1795365826676_9", "нет"),
        edge("e6", "le", "end"),
        edge("e7", "node_1795365826676_9", "end"),
    ]

    errors = validate_schema(nodes, edges)

    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape, errors
    message = escape[0]["message"]

    assert "loop1" in message, message
    assert "node_1795546651628_7" not in message, message
    assert "node_1795365826676_9" not in message, message
    assert "node_" not in message, message
    assert "перенаправьте" in message, message


def test_loop_escape_to_outer_loop_end() -> None:
    nodes, edges = nested_loops_schema("le_a")

    errors = validate_schema(nodes, edges)

    assert "loop_escape" in codes(errors), errors
    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape[0]["element_id"] == "d", escape
    assert "«b»" in escape[0]["message"], escape[0]["message"]


def test_loop_end_of_own_loop_is_allowed() -> None:
    nodes, edges = nested_loops_schema("le_b")

    errors = validate_schema(nodes, edges)

    assert errors == [], f"переход к концу своего цикла допустим: {errors}"
    assert "loop_escape" not in codes(errors)


def test_loop_escape_to_neighbour_loop_end() -> None:
    nodes = [
        node("start", "start"),
        loop_node("ls_a", "loop_start", "a", "i < 10"),
        node("d", "decision"),
        loop_node("le_a", "loop_end", "a"),
        loop_node("ls_b", "loop_start", "b", "j < 5"),
        node("p", "process"),
        loop_node("le_b", "loop_end", "b"),
        node("end", "end"),
    ]
    edges = [
        edge("e1", "start", "ls_a"),
        edge("e2", "ls_a", "d"),
        edge("e3", "d", "le_a", "да"),
        edge("e4", "d", "le_b", "нет"),
        edge("e5", "le_a", "ls_b"),
        edge("e6", "ls_b", "p"),
        edge("e7", "p", "le_b"),
        edge("e8", "le_b", "end"),
    ]

    errors = validate_schema(nodes, edges)

    escape = [e for e in errors if e["code"] == "loop_escape"]
    assert escape, errors
    assert escape[0]["element_id"] == "d", escape
    assert "«a»" in escape[0]["message"], escape[0]["message"]


# --- Переменные в условии цикла ------------------------------------


def variable_loop_schema(
    condition: str,
    init_text: str,
    body_text: str,
    extra_nodes: list | None = None,
    extra_edges: list | None = None,
) -> tuple[list, list]:
    """Цикл с заданной инициализацией и телом."""
    nodes = [
        node("start", "start"),
        node("init", "process", init_text or "init"),
        loop_node("ls", "loop_start", "loop1", condition),
        node("body", "process", body_text or "body"),
        loop_node("le", "loop_end", "loop1"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]
    if extra_nodes:
        nodes.extend(extra_nodes)
        edges.extend(extra_edges or [])
    return nodes, edges


def test_loop_variables_initialized_and_changed() -> None:
    """count и max заданы до цикла, count меняется в теле — ошибок нет."""
    nodes, edges = variable_loop_schema(
        condition="count < max",
        init_text="count = 0 max = 10",
        body_text="count = count + 1",
    )

    errors = validate_schema(nodes, edges)

    assert errors == [], f"переменные корректны: {errors}"


def test_loop_variable_not_initialized() -> None:
    """Переменная x есть в условии, но не задана до цикла."""
    nodes, edges = variable_loop_schema(
        condition="x > 0",
        init_text="",
        body_text="x = x - 1",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_var_not_initialized" in codes(errors), errors
    target = [e for e in errors if e["code"] == "loop_var_not_initialized"]
    assert target[0]["element_id"] == "ls", target
    assert "«x»" in target[0]["message"], target[0]
    assert "не задана до начала цикла" in target[0]["message"], target[0]
    assert "loop_var_not_changed" not in codes(errors), errors


def test_loop_variable_not_changed() -> None:
    """Переменная y задана, но в теле цикла не меняется."""
    nodes, edges = variable_loop_schema(
        condition="y < 100",
        init_text="y = 0",
        body_text="печатать y",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_var_not_changed" in codes(errors), errors
    target = [e for e in errors if e["code"] == "loop_var_not_changed"]
    assert target[0]["element_id"] == "ls", target
    assert "«y»" in target[0]["message"], target[0]
    assert "не изменяется в теле цикла" in target[0]["message"], target[0]
    assert "loop_var_not_initialized" not in codes(errors), errors


def test_loop_variable_partially_changed() -> None:
    """a и b меняются, c нет — ошибка только для c."""
    nodes, edges = variable_loop_schema(
        condition="a < b and c > 0",
        init_text="a = 0 b = 10 c = 1",
        body_text="a = a + 1 b = b - 1",
    )

    errors = validate_schema(nodes, edges)

    changed = [e for e in errors if e["code"] == "loop_var_not_changed"]
    assert len(changed) == 1, errors
    assert "«c»" in changed[0]["message"], changed[0]
    assert "loop_var_not_initialized" not in codes(errors), errors


def test_loop_variables_ignore_service_words_and_numbers() -> None:
    """and/or/not/true/false и числа не считаются переменными."""
    nodes, edges = variable_loop_schema(
        condition="step < 10 and not true",
        init_text="step = 0",
        body_text="step = step + 1",
    )

    errors = validate_schema(nodes, edges)

    assert errors == [], f"служебные слова не должны давать ошибок: {errors}"


def test_loop_variables_multiple_counters() -> None:
    """Два счётчика в условии: оба обязаны меняться."""
    nodes, edges = variable_loop_schema(
        condition="i < 10 and j < 5",
        init_text="i = 0 j = 0",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    changed = [e for e in errors if e["code"] == "loop_var_not_changed"]
    assert len(changed) == 1, errors
    assert "«j»" in changed[0]["message"], changed[0]


def test_loop_variable_initialized_from_io_block() -> None:
    """Блок ввода данных с именем переменной считается её инициализацией."""
    nodes, edges = variable_loop_schema(
        condition="n > 0",
        init_text="",
        body_text="n = n - 1",
    )
    # Заменяем пустой init на блок ввода-вывода.
    for item in nodes:
        if item["id"] == "init":
            item["type"] = "data"
            item["data"] = {"label": "ввод n", "nodeType": "data"}

    errors = validate_schema(nodes, edges)

    assert "loop_var_not_initialized" not in codes(errors), errors
    assert errors == [], f"ввод переменной считается инициализацией: {errors}"


def test_loop_variable_increment_forms() -> None:
    """Инкремент и составное присвоение считаются изменением."""
    nodes, edges = variable_loop_schema(
        condition="k < 5",
        init_text="k = 0",
        body_text="k++",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_var_not_changed" not in codes(errors), errors

    nodes, edges = variable_loop_schema(
        condition="m < 5",
        init_text="m = 0",
        body_text="m += 2",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_var_not_changed" not in codes(errors), errors


# --- Условие без оператора сравнения --------------------------------


def test_loop_condition_without_operator_is_invalid() -> None:
    """«i b» — не условие: нет ни одного оператора сравнения."""
    nodes, edges = variable_loop_schema(
        condition="i b",
        init_text="i = 0",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_condition_invalid" in codes(errors), errors
    target = [e for e in errors if e["code"] == "loop_condition_invalid"]
    assert target[0]["element_id"] == "ls", target
    assert "«i b»" in target[0]["message"], target[0]
    assert "не содержит оператора сравнения" in target[0]["message"], target[0]
    assert "i < 10" in target[0]["message"], target[0]


def test_loop_condition_without_operator_reports_only_invalid() -> None:
    """Без оператора не проверяем переменные: условия как такового нет."""
    nodes, edges = variable_loop_schema(
        condition="i b",
        init_text="i = 0",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    assert "loop_var_not_initialized" not in codes(errors), errors
    assert "loop_var_not_changed" not in codes(errors), errors


def test_loop_condition_invalid_on_end_boundary() -> None:
    """Оператор отсутствует у условия на loop_end — тоже ошибка."""
    nodes = [
        node("start", "start"),
        node("init", "process", "i = 0"),
        loop_node("ls", "loop_start", "loop1"),
        node("body", "process", "i = i + 1"),
        loop_node("le", "loop_end", "loop1", "i b"),
        node("end", "end"),
    ]
    edges = [
        edge("e0", "start", "init"),
        edge("e1", "init", "ls"),
        edge("e2", "ls", "body"),
        edge("e3", "body", "le"),
        edge("e4", "le", "end"),
    ]

    errors = validate_schema(nodes, edges)

    assert "loop_condition_invalid" in codes(errors), errors
    target = [e for e in errors if e["code"] == "loop_condition_invalid"]
    assert target[0]["element_id"] == "le", target


def test_loop_condition_valid_operators_pass() -> None:
    """Все допустимые операторы сравнения принимаются."""
    for operator in ("<", ">", "<=", ">=", "!=", "==", "="):
        nodes, edges = variable_loop_schema(
            condition=f"i {operator} 10",
            init_text="i = 0",
            body_text="i = i + 1",
        )

        errors = validate_schema(nodes, edges)

        assert "loop_condition_invalid" not in codes(errors), (
            f"оператор «{operator}» должен считаться допустимым: {errors}"
        )


# --- Незавершённые выражения ----------------------------------------


def test_unclosed_assignment_in_body() -> None:
    """«i =» в теле цикла — присваивание без правой части."""
    nodes, edges = variable_loop_schema(
        condition="i < 10",
        init_text="i = 0",
        body_text="i =",
    )

    errors = validate_schema(nodes, edges)

    assert "invalid_assignment" in codes(errors), errors
    target = [e for e in errors if e["code"] == "invalid_assignment"]
    assert target[0]["element_id"] == "body", target
    assert "Незавершенное присваивание" in target[0]["message"], target[0]


def test_unclosed_assignment_before_loop() -> None:
    """«i =» в блоке инициализации тоже ошибка."""
    nodes, edges = variable_loop_schema(
        condition="i < 10",
        init_text="i =",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    assert "invalid_assignment" in codes(errors), errors
    target = [e for e in errors if e["code"] == "invalid_assignment"]
    assert target[0]["element_id"] == "init", target


def test_unclosed_condition_without_right_operand() -> None:
    """«i <» — оператор сравнения без правого операнда."""
    nodes, edges = variable_loop_schema(
        condition="i <",
        init_text="i = 0",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    assert "invalid_condition" in codes(errors), errors
    target = [e for e in errors if e["code"] == "invalid_condition"]
    assert target[0]["element_id"] == "ls", target
    assert "Незавершенное условие" in target[0]["message"], target[0]


def test_unclosed_condition_without_left_operand() -> None:
    """«< 10» — оператор сравнения без левого операнда."""
    nodes, edges = variable_loop_schema(
        condition="< 10",
        init_text="i = 0",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    assert "invalid_condition" in codes(errors), errors
    target = [e for e in errors if e["code"] == "invalid_condition"]
    assert target[0]["element_id"] == "ls", target


def test_complete_expressions_are_valid() -> None:
    """«i = i + 1» и «i < 10» ошибок не дают."""
    nodes, edges = variable_loop_schema(
        condition="i < 10",
        init_text="i = 0",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    assert errors == [], f"корректные выражения: {errors}"


def test_compound_assignment_is_not_unclosed() -> None:
    """«i += 1» и «i++» — завершённые формы, ошибок нет."""
    nodes, edges = variable_loop_schema(
        condition="i < 10",
        init_text="i = 0",
        body_text="i += 1",
    )

    errors = validate_schema(nodes, edges)

    assert "invalid_assignment" not in codes(errors), errors
    assert errors == [], f"«i += 1» корректен: {errors}"


def test_equality_is_not_unclosed_assignment() -> None:
    """Двойное равно в условии не считается оборванным присваиванием."""
    nodes, edges = variable_loop_schema(
        condition="i == 0",
        init_text="i = 0",
        body_text="i = i + 1",
    )

    errors = validate_schema(nodes, edges)

    assert "invalid_assignment" not in codes(errors), errors
    assert "invalid_condition" not in codes(errors), errors
